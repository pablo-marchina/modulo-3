"""Tests for the pre-registered decision rule (src/final_model/decision_rule.py) on synthetic results.

Nothing here reads data/ or any panel file:
    python -m unittest discover -s tests -p test_decision_rule.py
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import decision_rule as dr  # noqa: E402

TABLE = "stratified_rate_benchmark"
RULE = {"margin": 0.5, "reference": TABLE,
        "tie_order": [TABLE, "decision_tree", "poisson_regression", "random_forest", "hgb_poisson", "gradient_boosting", dr.AUTOML]}
MONTHS = ["202508", "202509", "202510", "202511", "202512"]


def results(table_months, challengers, months=MONTHS):
    """challengers: name -> list of monthly values; pooled is the mean unless given as (values, pooled)."""
    rows, pooled = [], {}
    for month, value in zip(months, table_months):
        rows.append({"candidate": TABLE, "month": month, "value": value})
    pooled[TABLE] = sum(table_months) / len(table_months)
    for name, spec in challengers.items():
        values, pool = spec if isinstance(spec, tuple) else (spec, sum(spec) / len(spec))
        for month, value in zip(months, values):
            rows.append({"candidate": name, "month": month, "value": value})
        pooled[name] = pool
    return pd.DataFrame(rows), pd.Series(pooled)


class DecisionRuleTests(unittest.TestCase):
    base = [2.0, 2.0, 2.0, 2.0, 2.0]

    def decide(self, challengers, base=None, months=MONTHS, rule=RULE):
        base = self.base[: len(months)] if base is None else base
        monthly, pooled = results(base, challengers, months)
        return dr.decide(monthly, pooled, rule)

    def test_a_clear_winner_replaces_the_table(self):
        out = self.decide({"hgb_poisson": [1.0, 1.0, 1.0, 1.0, 1.0]})
        self.assertEqual(out["selected"], "hgb_poisson")
        self.assertEqual(out["challengers"]["hgb_poisson"]["months_won"], 5)

    def test_missing_the_margin_keeps_the_table(self):
        out = self.decide({"hgb_poisson": [1.6, 1.6, 1.6, 1.6, 1.6]})  # better by 0.4, margin 0.5
        self.assertEqual(out["selected"], TABLE)
        self.assertFalse(out["challengers"]["hgb_poisson"]["margin_ok"])
        self.assertTrue(out["challengers"]["hgb_poisson"]["wins_ok"])

    def test_the_margin_is_strict(self):
        out = self.decide({"hgb_poisson": [1.5, 1.5, 1.5, 1.5, 1.5]})  # better by exactly 0.5
        self.assertEqual(out["selected"], TABLE)
        self.assertFalse(out["challengers"]["hgb_poisson"]["margin_ok"])

    def test_missing_the_month_count_keeps_the_table(self):
        # huge pooled gain, but better than the table in only 3 of 5 months (4 needed)
        out = self.decide({"hgb_poisson": ([0.1, 0.1, 0.1, 3.0, 3.0], 1.0)})
        self.assertEqual(out["challengers"]["hgb_poisson"]["months_won"], 3)
        self.assertEqual(out["required_wins"], 4)
        self.assertEqual(out["selected"], TABLE)

    def test_a_month_is_won_only_when_strictly_lower(self):
        out = self.decide({"hgb_poisson": ([1.0, 1.0, 1.0, 2.0, 2.0], 0.5)})  # equal in two months
        self.assertEqual(out["challengers"]["hgb_poisson"]["months_won"], 3)
        self.assertEqual(out["selected"], TABLE)

    def test_four_of_five_months_is_enough(self):
        out = self.decide({"hgb_poisson": ([1.0, 1.0, 1.0, 1.0, 5.0], 1.0)})
        self.assertEqual(out["selected"], "hgb_poisson")

    def test_the_lowest_pooled_metric_wins_among_qualifying_challengers(self):
        out = self.decide({"hgb_poisson": [1.0] * 5, "random_forest": [0.8] * 5, "gradient_boosting": [1.2] * 5})
        self.assertEqual(out["selected"], "random_forest")

    def test_an_exact_tie_goes_to_the_simpler_model(self):
        out = self.decide({dr.AUTOML: [1.0] * 5, "hgb_poisson": [1.0] * 5, "decision_tree": [1.0] * 5})
        self.assertEqual(out["selected"], "decision_tree")
        out = self.decide({dr.AUTOML: [1.0] * 5, "hgb_poisson": [1.0] * 5})
        self.assertEqual(out["selected"], "hgb_poisson")

    def test_fewer_than_three_months_keeps_the_table(self):
        out = self.decide({"hgb_poisson": [0.1, 0.1]}, months=MONTHS[:2])
        self.assertEqual(out["selected"], TABLE)
        self.assertIn("fewer than 3", out["reason"])

    def test_required_wins_follow_ceil_of_four_fifths(self):
        self.assertEqual([dr.required_wins(n) for n in (3, 4, 5, 10, 15)], [3, 4, 4, 8, 12])
        three = self.decide({"hgb_poisson": [1.0, 1.0, 1.0]}, months=MONTHS[:3])
        self.assertEqual(three["selected"], "hgb_poisson")
        self.assertEqual(three["required_wins"], 3)
        two_of_three = self.decide({"hgb_poisson": ([1.0, 1.0, 5.0], 0.5)}, months=MONTHS[:3])
        self.assertEqual(two_of_three["selected"], TABLE)

    def test_blocked_months_are_recorded_and_not_counted(self):
        monthly, pooled = results([2.0] * 4, {"hgb_poisson": [1.0] * 4}, MONTHS[:4])
        out = dr.decide(monthly, pooled, RULE, blocked_months=["202512"])
        self.assertEqual(out["n_months"], 4)
        self.assertEqual(out["blocked_months"], ["202512"])
        self.assertEqual(out["required_wins"], 4)

    def test_a_worse_challenger_never_wins(self):
        out = self.decide({"random_forest": [3.0] * 5})
        self.assertEqual(out["selected"], TABLE)
        self.assertLess(out["challengers"]["random_forest"]["improvement"], 0)

    def test_infinite_results_are_refused(self):
        monthly, pooled = results(self.base, {"hgb_poisson": [1.0] * 5})
        for bad_pooled in ({TABLE: float("inf")}, {"hgb_poisson": float("inf")}, {"hgb_poisson": float("-inf")}):
            broken = pooled.copy()
            for name, value in bad_pooled.items():
                broken[name] = value
            with self.assertRaises(ValueError):
                dr.decide(monthly, broken, RULE)
        inf_month = monthly.copy()
        inf_month.loc[inf_month["candidate"] == "hgb_poisson", "value"] = float("inf")
        with self.assertRaises(ValueError):
            dr.decide(inf_month, pooled, RULE)

    def test_no_month_at_all_falls_back_to_the_table(self):
        out = dr.no_month_decision(RULE, blocked_months=["202508", "202509"])
        self.assertEqual(out["selected"], TABLE)
        self.assertEqual(out["n_months"], 0)
        self.assertEqual(out["blocked_months"], ["202508", "202509"])
        self.assertIn("no test month", out["reason"])

    def test_bad_inputs_raise(self):
        monthly, pooled = results(self.base, {"hgb_poisson": [1.0] * 5})
        with self.assertRaises(ValueError):
            dr.decide(monthly.drop(monthly.index[-1]), pooled, RULE)  # a missing candidate-month
        with self.assertRaises(ValueError):
            dr.decide(monthly, pooled.drop("hgb_poisson"), RULE)  # pooled does not cover the candidates
        with self.assertRaises(ValueError):
            dr.decide(monthly.assign(value=monthly["value"].where(monthly.index != 0)), pooled, RULE)  # NaN
        with self.assertRaises(ValueError):
            dr.decide(monthly[monthly["candidate"] != TABLE], pooled, RULE)  # reference missing
        unknown, upooled = results(self.base, {"mystery_model": [1.0] * 5})
        with self.assertRaises(ValueError):
            dr.decide(unknown, upooled, RULE)  # no place in the tie order

    def test_the_rule_is_read_from_the_pre_registration(self):
        rule = dr.load_rule()
        self.assertAlmostEqual(rule["margin"], 0.1 * 0.4071405695372523, places=12)
        self.assertEqual(rule["reference"], TABLE)
        self.assertEqual(rule["tie_order"][0], TABLE)
        self.assertEqual(rule["tie_order"][-1], dr.AUTOML)
        self.assertEqual(len(set(rule["tie_order"])), 7)


if __name__ == "__main__":
    unittest.main()
