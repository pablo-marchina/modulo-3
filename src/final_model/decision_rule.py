"""The pre-registered decision rule of the Artifact 8 out-of-time test.

`decide` applies the rule fixed in `assets/final_model/preregistration_art8.json` to a table of
per-candidate results. It computes no metric and reads no panel file; it only compares numbers it is
given, so it can be tested on synthetic results before any Aug-Dec month exists.

The rule (see the pre-registration for the full text):
- the reference is the stratified rate table;
- a challenger replaces it only if (1) its pooled primary metric is lower than the table's by MORE than
  the margin, and (2) its primary metric is STRICTLY lower than the table's in at least ceil(0.8 x n) of
  the n available test months, with n >= 3;
- among qualifying challengers the lowest pooled metric wins; exact ties go to the simpler model in the
  pre-registered order; otherwise (or with fewer than 3 months) the rate table is the final model.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from . import config
except ImportError:  # run outside the package
    import config  # type: ignore[no-redef]

AUTOML = "automl_champion"
MIN_MONTHS = 3
WIN_SHARE_NUMERATOR, WIN_SHARE_DENOMINATOR = 4, 5  # 0.8, kept as integers to avoid float rounding
TIE_TOLERANCE = 1e-12
# How the tie order is spelled in the pre-registration text, mapped to the candidate names used here.
_TIE_NAMES = {
    "rate table": config.BENCHMARK,
    "decision tree": "decision_tree",
    "poisson regression": "poisson_regression",
    "random forest": "random_forest",
    "hgb_poisson": "hgb_poisson",
    "gradient_boosting": "gradient_boosting",
    "automl": AUTOML,
}


def required_wins(n_months: int) -> int:
    """ceil(0.8 x n), in integer arithmetic (4 of 5 months, 3 of 3, 4 of 4)."""
    return -(-WIN_SHARE_NUMERATOR * n_months // WIN_SHARE_DENOMINATOR)


def load_rule(repo: Path = config.REPO_ROOT) -> dict:
    """The rule parameters, read from the pre-registration and cross-checked against the ART 7 files."""
    pre = json.loads((repo / config.PREREGISTRATION_PATH).read_text(encoding="utf-8"))
    rule = pre["decision_rule"]
    margin = float(rule["margin"]["value"])

    art7 = json.loads((repo / config.DECISION_RULE_PATH).read_text(encoding="utf-8"))
    expected = float(art7["near_tie_std_fraction"]) * float(art7["benchmark_development_cv_mae_std"])
    if not math.isclose(margin, expected, rel_tol=0, abs_tol=TIE_TOLERANCE):
        raise ValueError(f"pre-registered margin {margin} != near_tie_std_fraction x benchmark std = {expected}")
    conditions = " ".join(rule["conditions_for_a_challenger_to_replace_the_table"])
    if "ceil(0.8 x n)" not in conditions or "n >= 3" not in conditions:
        raise ValueError("the pre-registration no longer states the month rule this module implements")

    text = rule["several_challengers"]
    found = re.search(r"in the order (.+)$", text)
    if not found:
        raise ValueError(f"cannot read the tie order from the pre-registration: {text!r}")
    spelled = [part.strip() for part in found.group(1).split(",")]
    unknown = [part for part in spelled if part not in _TIE_NAMES]
    if unknown:
        raise ValueError(f"unknown names in the pre-registered tie order: {unknown}")
    return {"margin": margin, "tie_order": [_TIE_NAMES[part] for part in spelled], "reference": config.BENCHMARK}


def no_month_decision(rule: dict, blocked_months=()) -> dict:
    """The registered fallback when no test month passes the completeness gate: the rate table (n = 0)."""
    return {
        "reference": rule["reference"], "margin": float(rule["margin"]), "n_months": 0, "months": [],
        "blocked_months": list(blocked_months), "required_wins": required_wins(0), "reference_pooled": None,
        "challengers": {}, "selected": rule["reference"],
        "reason": f"no test month passed the completeness gate; fewer than {MIN_MONTHS} months, so no challenger can replace the rate table",
    }


def decide(monthly: pd.DataFrame, pooled: pd.Series, rule: dict, blocked_months=()) -> dict:
    """Apply the rule once.

    `monthly` has columns candidate, month and value (the primary metric for that candidate and month);
    `pooled` maps each candidate to its pooled primary metric over the available months. Lower is better.
    """
    reference, margin, order = rule["reference"], float(rule["margin"]), list(rule["tie_order"])
    if set(monthly.columns) < {"candidate", "month", "value"}:
        raise ValueError("monthly needs the columns candidate, month and value")
    if reference not in pooled.index or reference not in set(monthly["candidate"]):
        raise ValueError(f"the reference {reference!r} is missing from the results")
    candidates = set(monthly["candidate"])
    if candidates != set(pooled.index):
        raise ValueError("monthly and pooled results do not cover the same candidates")
    unknown = candidates - set(order)
    if unknown:
        raise ValueError(f"candidates without a place in the tie order: {sorted(unknown)}")
    if not (np.isfinite(monthly["value"].to_numpy(dtype=float)).all() and np.isfinite(pooled.to_numpy(dtype=float)).all()):
        raise ValueError("missing or non-finite results; refusing to decide")
    if monthly.duplicated(["candidate", "month"]).any():
        raise ValueError("duplicate candidate-month results")
    table = monthly.pivot(index="month", columns="candidate", values="value")
    if table.isna().any().any():
        raise ValueError("every candidate must have a result for every available month")
    months = sorted(table.index)
    n = len(months)

    decision = {
        "reference": reference,
        "margin": margin,
        "n_months": n,
        "months": months,
        "blocked_months": list(blocked_months),
        "required_wins": required_wins(n),
        "reference_pooled": float(pooled[reference]),
        "challengers": {},
    }
    if n < MIN_MONTHS:
        decision.update(selected=reference, reason=f"fewer than {MIN_MONTHS} test months available ({n}); no challenger can replace the rate table")
        decision["challengers"] = {name: _evidence(name, table, pooled, reference, margin, decision["required_wins"]) for name in sorted(candidates - {reference})}
        return decision

    evidence = {name: _evidence(name, table, pooled, reference, margin, decision["required_wins"]) for name in sorted(candidates - {reference})}
    decision["challengers"] = evidence
    qualifying = [name for name, e in evidence.items() if e["qualifies"]]
    if not qualifying:
        decision.update(selected=reference, reason="no challenger beats the rate table by more than the margin and in enough months")
        return decision
    rank = {name: i for i, name in enumerate(order)}
    qualifying.sort(key=lambda name: (round(evidence[name]["pooled"] / TIE_TOLERANCE) * TIE_TOLERANCE, rank[name]))
    chosen = qualifying[0]
    decision.update(selected=chosen, reason=f"{chosen} qualifies and has the lowest pooled metric among {len(qualifying)} qualifying challenger(s)")
    return decision


def _evidence(name: str, table: pd.DataFrame, pooled: pd.Series, reference: str, margin: float, needed: int) -> dict:
    won = int((table[name] < table[reference]).sum())  # strictly lower in the month
    improvement = float(pooled[reference] - pooled[name])
    margin_ok = improvement > margin  # strictly more than the margin
    wins_ok = won >= needed
    return {"pooled": float(pooled[name]), "improvement": improvement, "margin_ok": bool(margin_ok),
            "months_won": won, "wins_ok": bool(wins_ok), "qualifies": bool(margin_ok and wins_ok)}
