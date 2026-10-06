#!/usr/bin/env python3
"""Apply the gate and the adoption rule for the temporal candidates (mode-B substitution).

Reads the pre-registered rules from `config/temporal_adoption.json` and a metrics file with the
observed windows and the (single) clean-final result, then emits a decision record. It never changes
the config; the substitution itself is a manual config change (see the runbook).

Input JSON schema:
{
  "observed": [{"candidate": "V8", "window": "202509", "relative_improvement": 0.03}, ...],
  "final":    [{"candidate": "V8", "relative_improvement": 0.05, "ci_low": 0.02, "ci_high": 0.09,
                "win_rate_weighted": 0.55, "win_rate_unweighted": 0.52, "concentration": 0.60,
                "windows_improved": 2, "windows_total": 3, "sign": 1}, ...]
}
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ADOPTION_REL = Path("config") / "temporal_adoption.json"


def load_rules(repo=REPO_ROOT) -> dict:
    return json.loads((Path(repo) / ADOPTION_REL).read_text(encoding="utf-8"))


def required_improved(fraction: float, n: int) -> int:
    """The smallest integer count that satisfies "improve in >= ``fraction`` of ``n`` windows".

    The config stores 0.6666666667 for 2/3, so float arithmetic makes the common case
    ``2 >= 0.6666666667 * 3 = 2.0000000001`` fail. Recovering the exact rational (2/3) and comparing
    integers makes the documented ``>= 2 of 3`` rule hold.
    """
    frac = Fraction(str(fraction)).limit_denominator(1000)
    return -(-frac.numerator * n // frac.denominator)  # ceil(num*n / den)


def gate(observed: list[dict], rules: dict) -> dict:
    """Per candidate: did it improve > g in >= 2/3 of the observed windows?"""
    g = rules["gate_min_improvement"]
    fraction = rules["gate_fraction"]
    by_candidate: dict[str, list[float]] = {}
    for row in observed:
        by_candidate.setdefault(row["candidate"], []).append(float(row["relative_improvement"]))
    out = {}
    for candidate, improvements in by_candidate.items():
        n = len(improvements)
        improved = sum(1 for value in improvements if value > g)
        out[candidate] = {
            "windows": n,
            "improved": improved,
            "required": required_improved(fraction, n),
            "pass": n > 0 and improved >= required_improved(fraction, n),
        }
    return out


def adoption(final: list[dict], rules: dict) -> dict:
    """Per candidate: check every adoption criterion on the clean final."""
    out = {}
    for row in final:
        checks = {
            "ci_lower": row.get("ci_low", float("nan")) >= rules["adoption_min_ci_lower"],
            "win_rate_weighted": row.get("win_rate_weighted", float("nan")) >= rules["adoption_min_win_rate"],
            "win_rate_unweighted": row.get("win_rate_unweighted", float("nan")) >= rules["adoption_min_win_rate"],
            "concentration": row.get("concentration", float("inf")) <= rules["gain_concentration_bound"],
            "windows": row.get("windows_improved", 0) >= rules["adoption_windows_reproduced"][0],
            "same_sign": (row.get("sign", 0) > 0) if rules["same_sign_on_final"] else True,
        }
        out[row["candidate"]] = {"checks": checks, "adopt": all(checks.values()), "row": row}
    return out


def decide(observed: list[dict], final: list[dict], rules: dict) -> dict:
    gate_result = gate(observed, rules)
    passing = [c for c, r in gate_result.items() if r["pass"]]
    if not passing:
        return {"gate": gate_result, "adoption": {}, "adopted": None, "outcome": "B (gate failed; benchmark stands)"}
    final_for_passing = [row for row in final if row["candidate"] in passing]
    adoption_result = adoption(final_for_passing, rules)
    adoptable = [c for c, r in adoption_result.items() if r["adopt"]]
    # prefer the leading candidate if it is adoptable, else the best adoptable by ci_lower
    order = {c: i for i, c in enumerate(rules.get("candidates", []))}
    adoptable.sort(key=lambda c: (order.get(c, 99), -adoption_result[c]["row"].get("ci_low", 0)))
    adopted = adoptable[0] if adoptable else None
    outcome = f"{adopted} adopted (mode-B replacement)" if adopted else "no candidate passed adoption"
    return {"gate": gate_result, "adoption": adoption_result, "adopted": adopted, "outcome": outcome}


def _selfcheck() -> None:
    rules = {
        "gate_min_improvement": 0.02,
        "gate_fraction": 2 / 3,
        "adoption_min_ci_lower": 0.01,
        "adoption_min_win_rate": 0.5,
        "gain_concentration_bound": 0.73,
        "adoption_windows_reproduced": [2, 3],
        "same_sign_on_final": True,
        "candidates": ["V6", "V7", "V8"],
    }
    observed = [
        {"candidate": "V6", "window": "202509", "relative_improvement": 0.01},
        {"candidate": "V6", "window": "202510", "relative_improvement": 0.03},
        {"candidate": "V8", "window": "202509", "relative_improvement": 0.05},
        {"candidate": "V8", "window": "202510", "relative_improvement": 0.04},
        {"candidate": "V8", "window": "202511", "relative_improvement": 0.03},
    ]
    final = [
        {"candidate": "V6", "ci_low": -0.01, "win_rate_weighted": 0.55, "win_rate_unweighted": 0.54,
         "concentration": 0.8, "windows_improved": 2, "windows_total": 3, "sign": 1},
        {"candidate": "V8", "ci_low": 0.05, "win_rate_weighted": 0.56, "win_rate_unweighted": 0.52,
         "concentration": 0.6, "windows_improved": 2, "windows_total": 3, "sign": 1},
    ]
    result = decide(observed, final, rules)
    assert result["gate"]["V6"]["pass"] is False, result["gate"]  # V6 only 1/2 > 2%
    assert result["gate"]["V8"]["pass"] is True
    assert result["adopted"] == "V8", result
    # a failing gate returns outcome B
    fail = decide([{"candidate": "V8", "window": "202509", "relative_improvement": 0.0}], final, rules)
    assert fail["adopted"] is None and "B" in fail["outcome"]
    print("adopt self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Apply the temporal adoption rule.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--eval", type=Path, required=False, help="metrics JSON (observed + final)")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0
    if args.eval is None:
        parser.error("--eval is required (or --selfcheck)")

    rules = load_rules(Path(args.repo))["rules"]
    rules["candidates"] = load_rules(Path(args.repo)).get("candidates", [])
    payload = json.loads(Path(args.eval).read_text(encoding="utf-8"))
    result = decide(payload.get("observed", []), payload.get("final", []), rules)
    record = Path(args.repo) / "assets" / "temporal" / "temporal_decision_record.json"
    record.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"[adopt] adopted: {result['adopted']} | {result['outcome']}")
    print(f"  -> {record}")
    return 0


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
