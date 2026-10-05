"""Tests for the final-model decision and the operational model (src/final_model/final_decision.py).

Nothing here reads data/ or any panel file: the panel is synthetic, and the lock and the Artifact 7 files are the
committed ones.
    python -m unittest discover -s tests -p test_final_decision.py
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "final_model"))
sys.path.insert(0, str(ROOT / "tests"))
import config  # noqa: E402
import final_decision as fd  # noqa: E402
from test_out_of_time import synthetic_frame  # noqa: E402


def synthetic_panel() -> pd.DataFrame:
    frames = []
    for i, month in enumerate(config.SEASONALITY_MONTHS):
        frames.append(synthetic_frame(i, municipalities=40, sealed=10).assign(reference_month=month))
    panel = pd.concat(frames, ignore_index=True)
    return panel[fd.PANEL_COLUMNS]


class OperationalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = synthetic_panel()
        cls.table = fd.fit_operational(cls.panel)
        cls.base = fd.score_operational(cls.panel, cls.table)

    def test_the_table_is_fit_on_every_row_including_sealed_municipalities(self):
        self.assertTrue(self.table.operational)
        self.assertEqual(self.table.model_version, fd.OPERATIONAL_VERSION)
        self.assertEqual(int(self.table.support["n_rows"].sum()), len(self.panel))

    def test_every_row_is_scored_as_operational_and_the_invariants_hold(self):
        checks = fd.check_operational(self.panel, self.table, self.base)
        self.assertEqual(checks["rows"], len(self.panel))
        self.assertTrue(checks["refit_identical"])
        self.assertLess(checks["max_stratum_conservation_gap"], 1e-6)
        self.assertEqual(set(self.base["prediction_origin"]), {fd.OPERATIONAL_ORIGIN})
        self.assertAlmostEqual(checks["total_expected_events"], checks["total_observed_claims"], places=6)

    def test_a_tampered_prediction_breaks_conservation(self):
        broken = self.base.copy()
        broken.loc[broken.index[0], "predicted_expected_events"] += 1.0
        with self.assertRaises(AssertionError):
            fd.check_operational(self.panel, self.table, broken)

    def test_a_wrong_origin_is_refused(self):
        broken = self.base.copy()
        broken["prediction_origin"] = "OOF_DEVELOPMENT"
        with self.assertRaises(AssertionError):
            fd.check_operational(self.panel, self.table, broken)

    def test_the_operational_table_holds_aggregated_rates_only(self):
        hashes = {"stacked": {"path": "x", "sha256_lf": "0"}, "months": {}}
        payload = fd.operational_table_payload(self.table, self.panel, hashes)
        self.assertEqual(payload["prediction_origin"], "OPERATIONAL")
        self.assertEqual(len(payload["strata"]), len(self.table.rates))
        for stratum in payload["strata"]:
            self.assertEqual(set(stratum), {*fd.scoring.STRATUM_KEYS, "rate_per_1000", "training_rows", "training_exposure"})
        self.assertNotIn(config.GROUP_COLUMN, json.dumps(payload["strata"]))  # no municipality ever appears


class DecisionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = fd.load_lock(ROOT)
        cls.payload = fd.decision_payload(cls.lock, fd.read_json(ROOT, config.DECISION_RULE_PATH), fd.read_json(ROOT, config.SEALED_LOCK_PATH),
                                          {"fit": {"rows": 1, "municipalities": 1}}, {"strata": 1}, None)

    def test_the_decision_is_the_locks_and_nothing_else(self):
        decision = self.payload["decision"]
        self.assertEqual(decision["selected_estimator"], self.lock["decision"]["selected"])
        self.assertEqual(decision["challengers"], self.lock["decision"]["challengers"])
        self.assertEqual(decision["margin"], self.lock["decision"]["margin"])

    def test_the_three_kinds_of_evidence_are_kept_apart(self):
        evidence = self.payload["evaluation_version"]["evidence_kept_apart"]
        self.assertEqual(set(evidence), {"development_out_of_fold", "sealed_municipality_holdout", "out_of_time_aug_dec_2025"})
        self.assertAlmostEqual(evidence["out_of_time_aug_dec_2025"]["exposure_weighted_mae_pooled"], self.lock["decision"]["reference_pooled"])
        self.assertEqual(list(evidence["out_of_time_aug_dec_2025"]["exposure_weighted_mae_by_month"]), list(config.TEST_MONTHS))
        self.assertIn("consumed once", evidence["sealed_municipality_holdout"]["reads_as"])

    def test_the_operational_version_reports_no_metric(self):
        operational = self.payload["operational_version"]
        self.assertTrue(operational["never_quoted_as_evidence"])
        self.assertFalse(any("mae" in key.lower() for key in operational))

    def test_the_markdown_states_the_decision_and_the_caveats(self):
        text = fd.render_markdown(self.payload)
        for needle in ("Selected estimator: the stratified-rate benchmark", "Sealed municipality holdout (Artifact 7)",
                       "not independent confirmation", "in-sample by construction", "A negative improvement means the challenger is worse"):
            self.assertIn(needle, text)

    def test_a_lock_with_blocked_months_or_the_wrong_artifact_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / config.OUT_OF_TIME_LOCK_PATH).parent.mkdir(parents=True)
            shutil.copy(ROOT / config.OUT_OF_TIME_LOCK_PATH, root / config.OUT_OF_TIME_LOCK_PATH)
            lock = json.loads((root / config.OUT_OF_TIME_LOCK_PATH).read_text(encoding="utf-8"))
            for change in (lambda d: d.update(blocked_months=[{"month": "202511", "reasons": ["x"]}]),
                           lambda d: d.update(artifact="something_else"),
                           lambda d: d["decision"].update(months=["202508", "202509"])):
                broken = json.loads(json.dumps(lock))
                change(broken)
                (root / config.OUT_OF_TIME_LOCK_PATH).write_text(json.dumps(broken), encoding="utf-8")
                with self.assertRaises(ValueError):
                    fd.load_lock(root)

    def test_a_panel_missing_a_month_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / fd.STACKED_PANEL).parent.mkdir(parents=True)
            synthetic_panel().query("reference_month != '202509'").to_csv(root / fd.STACKED_PANEL, index=False)
            with self.assertRaises(ValueError):
                fd.load_panel(root)


if __name__ == "__main__":
    unittest.main()
