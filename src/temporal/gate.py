"""Gate E1->E2 and outcome classification (plan §9, §14).

The gate is quantitative and has no segment analysis: at least one temporal candidate must improve
the aggregate relative WMAE by more than `g` in at least 2/3 of the validation windows. If none
does, the study ends with outcome B (the benchmark stands; Pablo's hypothesis is not replicated).
"""

from __future__ import annotations

import math

import pandas as pd

from .models import BENCHMARK, SIMPLE_AVERAGE

# Temporal candidates eligible for the gate: individuals and the 50/50 simple average.
CANDIDATES = ("naive", "autoets", "autoarima", SIMPLE_AVERAGE)
# Candidates that, if they win, mean a combination beat the individuals (outcome D).
COMBINATION = {SIMPLE_AVERAGE}


def gate_e1(frame: pd.DataFrame, protocol) -> dict:
    """Evaluate the quantitative E1->E2 gate over the validation windows (full universe)."""
    validation = frame[(frame["partition"] == "validation") & (frame["universe"] == "full")]
    detail = {}
    passed = []
    for model in CANDIDATES:
        rows = validation[validation["model"] == model]
        n = int(rows["target_month"].nunique())
        improved = int((rows["relative_improvement"] > protocol.gate_min_improvement).sum())
        ok = n > 0 and improved * 3 >= n * 2
        detail[model] = {"windows": n, "improved": improved, "pass": ok}
        if ok:
            passed.append(model)
    return {
        "verdict": "PASS" if passed else "FAIL",
        "threshold": protocol.gate_min_improvement,
        "passing": passed,
        "detail": detail,
    }


def classify_outcome(frame: pd.DataFrame, gate: dict, protocol=None) -> dict:
    """Map the results onto plan §14 outcomes.

    A: a temporal individual wins; D: the simple average (a combination) wins; B: the benchmark
    stands. C (segment) and E (hierarchical) need the E3/E5 variants and are only reached later.
    """
    if gate.get("verdict") != "PASS":
        return {"outcome": "B", "meaning": "benchmark stands; Pablo's hypothesis not replicated"}
    passing = gate.get("passing", [])
    if passing and all(model in COMBINATION for model in passing):
        return {"outcome": "D", "meaning": "the simple average beats the individuals"}
    return {"outcome": "A", "meaning": "a temporal individual clearly wins"}


def _selfcheck() -> None:
    proto = type("P", (), {"gate_min_improvement": 0.02})()
    rows = []
    for month in ("202509", "202510", "202511"):
        for model in (BENCHMARK, "naive", "autoets", "autoarima", SIMPLE_AVERAGE):
            # autoets improves in 2/3 windows; the rest do not
            improvement = 0.05 if (model == "autoets" and month != "202511") else -0.01
            rows.append(
                {
                    "partition": "validation",
                    "universe": "full",
                    "model": model,
                    "target_month": month,
                    "relative_improvement": 0.0 if model == BENCHMARK else improvement,
                }
            )
    frame = pd.DataFrame(rows)
    gate = gate_e1(frame, proto)
    assert gate["verdict"] == "PASS", gate
    assert "autoets" in gate["passing"]
    outcome = classify_outcome(frame, gate)
    assert outcome["outcome"] == "A", outcome
    # a frame with no improvement fails the gate and returns outcome B
    frame["relative_improvement"] = 0.0
    gate_fail = gate_e1(frame, proto)
    assert gate_fail["verdict"] == "FAIL"
    assert classify_outcome(frame, gate_fail)["outcome"] == "B"
    print("gate self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
