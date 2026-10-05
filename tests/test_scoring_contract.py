"""Tests for the scoring contract (src/final_model/scoring.py) on a synthetic fixture.

The fixture is built here, so nothing reads `data/`, and CI can run this without project data:
    python -m unittest discover -s tests -v
"""

import dataclasses
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import scoring  # noqa: E402

KEYS = scoring.STRATUM_KEYS
EXPOSURE = scoring.EXPOSURE_COLUMN
TARGET = scoring.TARGET_COLUMN


def make_frame(split="development", n_municipalities=3):
    strata = pd.MultiIndex.from_product(
        [["AC", "AM"], ["breast_imaging", "radiotherapy"], ["<40", "40-49"], ["Feminino", "Masculino"]],
        names=KEYS,
    ).to_frame(index=False)
    rng = np.random.default_rng(0)
    frames = []
    for i in range(n_municipalities):
        frame = strata.assign(CD_MUNICIPIO_BENEFICIARIO=f"m{i}")
        frame[EXPOSURE] = rng.integers(50, 500, len(frame)).astype(float)
        frame[TARGET] = rng.gamma(2.0, 2.0, len(frame))
        frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    out["split"] = split
    return out


class ScoringContractTests(unittest.TestCase):
    def setUp(self):
        self.train = make_frame()
        self.model = scoring.fit_rate_table(self.train, "test")

    def predict(self, frame, origin="OOF_DEVELOPMENT"):
        return scoring.predict(frame, self.model, origin)

    def test_output_has_exactly_the_nine_contract_columns_in_order(self):
        out = self.predict(self.train)
        self.assertEqual(
            list(out.columns),
            [
                "predicted_rate_per_1000",
                "predicted_expected_events",
                "training_support_n",
                "training_support_exposure",
                "fallback_level",
                "out_of_support_flag",
                "evidence_type",
                "prediction_origin",
                "model_version",
            ],
        )
        self.assertTrue(out.index.equals(self.train.index))

    def test_expected_events_follow_the_formula(self):
        out = self.predict(self.train)
        expected = out["predicted_rate_per_1000"] / 1000 * self.train[EXPOSURE]
        np.testing.assert_allclose(out["predicted_expected_events"], expected)

    def test_rate_is_the_exposure_weighted_mean_per_stratum(self):
        out = self.predict(self.train)
        weighted = self.train.assign(num=self.train[EXPOSURE] * self.train[TARGET]).groupby(KEYS)[["num", EXPOSURE]].sum()
        rate = weighted["num"] / weighted[EXPOSURE]
        row = self.train.iloc[0]
        np.testing.assert_allclose(out["predicted_rate_per_1000"].iloc[0], rate.loc[tuple(row[KEYS])])

    def test_seen_stratum_reports_its_training_support(self):
        out = self.predict(self.train)
        first = self.train.iloc[0]
        same = self.train[(self.train[KEYS] == first[KEYS]).all(axis=1)]
        self.assertEqual(len(same), 3)  # one row per fixture municipality
        self.assertEqual(out["training_support_n"].iloc[0], len(same))
        np.testing.assert_allclose(out["training_support_exposure"].iloc[0], same[EXPOSURE].sum())
        self.assertTrue((out["training_support_n"] > 0).all())

    def test_labels_land_in_the_output_columns(self):
        out = scoring.predict(self.train.head(2), self.model, "SEALED_HOLDOUT", evidence_type="POST_STRATIFIED")
        self.assertEqual(set(out["model_version"]), {"test"})
        self.assertEqual(set(out["evidence_type"]), {"POST_STRATIFIED"})
        self.assertEqual(set(out["prediction_origin"]), {"SEALED_HOLDOUT"})
        self.assertEqual(set(self.predict(self.train.head(2))["evidence_type"]), {"MODEL_PREDICTED"})

    def test_unseen_stratum_gets_the_table_mean_and_is_flagged(self):
        frame = self.train.head(2).copy()
        frame.loc[frame.index[0], "SEXO"] = "Desconhecido"
        out = self.predict(frame)
        self.assertTrue(out["out_of_support_flag"].iloc[0])
        self.assertEqual(out["fallback_level"].iloc[0], scoring.FALLBACK_TABLE_MEAN)
        np.testing.assert_allclose(out["predicted_rate_per_1000"].iloc[0], float(self.model.rates.mean()))
        self.assertEqual(out["training_support_n"].iloc[0], 0)
        self.assertEqual(out["training_support_exposure"].iloc[0], 0.0)
        self.assertFalse(out["out_of_support_flag"].iloc[1])
        self.assertEqual(out["fallback_level"].iloc[1], scoring.FALLBACK_STRATUM)
        self.assertFalse(out.isna().any().any())

    def test_zero_exposure_row_is_flagged_with_zero_events(self):
        frame = self.train.head(2).copy()
        frame.loc[frame.index[0], EXPOSURE] = 0.0
        out = self.predict(frame)
        self.assertTrue(out["out_of_support_flag"].iloc[0])
        self.assertEqual(out["predicted_expected_events"].iloc[0], 0.0)
        self.assertTrue(np.isfinite(out["predicted_rate_per_1000"].iloc[0]))
        self.assertFalse(out["out_of_support_flag"].iloc[1])

    def test_bad_exposure_raises(self):
        for bad in (-1.0, np.nan, np.inf):
            frame = self.train.head(2).copy()
            frame[EXPOSURE] = frame[EXPOSURE].astype(float)
            frame.loc[frame.index[0], EXPOSURE] = bad
            with self.subTest(exposure=bad), self.assertRaises(ValueError):
                self.predict(frame)

    def test_negative_or_non_finite_rates_raise_and_are_never_clipped(self):
        for bad in (-1.0, np.nan, np.inf):
            broken = dataclasses.replace(self.model, rates=self.model.rates * 0 + bad)
            with self.subTest(rate=bad), self.assertRaises(ValueError):
                scoring.predict(self.train.head(2), broken, "OOF_DEVELOPMENT")

    def test_selection_mode_refuses_sealed_rows_and_a_missing_split_column(self):
        with self.assertRaises(ValueError):
            scoring.fit_rate_table(pd.concat([self.train, make_frame("sealed_holdout")], ignore_index=True), "x")
        with self.assertRaises(KeyError):
            scoring.fit_rate_table(self.train.drop(columns="split"), "x")

    def test_operational_mode_accepts_sealed_rows_and_marks_the_table(self):
        both = pd.concat([self.train, make_frame("sealed_holdout", n_municipalities=2)], ignore_index=True)
        model = scoring.fit_rate_table(both, "op", operational=True)
        self.assertTrue(model.operational)
        self.assertFalse(self.model.operational)

    def test_model_version_is_required(self):
        with self.assertRaises(TypeError):
            scoring.fit_rate_table(self.train)

    def test_origin_and_evidence_type_are_validated(self):
        with self.assertRaises(ValueError):
            self.predict(self.train, origin="DEVELOPMENT")
        with self.assertRaises(ValueError):
            scoring.predict(self.train, self.model, "OOF_DEVELOPMENT", evidence_type="PATIENTS")
        for origin in scoring.PREDICTION_ORIGINS:
            self.assertEqual(self.predict(self.train.head(1), origin)["prediction_origin"].iloc[0], origin)

    def test_missing_columns_raise(self):
        with self.assertRaises(KeyError):
            self.predict(self.train.drop(columns=[EXPOSURE]))


if __name__ == "__main__":
    unittest.main()
