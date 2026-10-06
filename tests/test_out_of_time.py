"""Tests for the out-of-time month loader (src/final_model/out_of_time.py) on synthetic panel months.

Nothing here reads data/ or any real panel file:
    python -m unittest discover -s tests -p test_out_of_time.py
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import config  # noqa: E402
import decision_rule  # noqa: E402
import out_of_time as oot  # noqa: E402

PANEL = Path("panel")
MANIFEST = Path("manifest.csv")
STATES = oot.STATES


def make_manifest() -> pd.DataFrame:
    """100 municipalities across the seven states; the last 93 are sealed, as in the real split."""
    rows = [{config.GROUP_COLUMN: f"{110000 + i}", config.STATE_COLUMN: STATES[i % 7],
             config.SPLIT_COLUMN: oot.DEVELOPMENT if i < 7 else oot.SEALED} for i in range(100)]
    return pd.DataFrame(rows)


def make_month(manifest: pd.DataFrame, split_in_file: str = oot.DEVELOPMENT) -> pd.DataFrame:
    rows = []
    for _, m in manifest.iterrows():
        for category in config.SERVICES:
            for age in oot.AGE_BUCKETS[:5]:
                for sex in oot.SEXES:
                    rows.append({config.GROUP_COLUMN: m[config.GROUP_COLUMN], config.STATE_COLUMN: m[config.STATE_COLUMN],
                                 "category": category, "age_bucket": age, "SEXO": sex,
                                 config.EXPOSURE_COLUMN: 40, "claim_count": 2, "rate_per_link": 0.05,
                                 config.TARGET_COLUMN: 50.0, config.SPLIT_COLUMN: split_in_file})
    return pd.DataFrame(rows)


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        (self.repo / PANEL).mkdir()
        (self.repo / config.SEALED_LOCK_PATH).parent.mkdir(parents=True)
        shutil.copy(Path(__file__).resolve().parents[1] / config.SEALED_LOCK_PATH, self.repo / config.SEALED_LOCK_PATH)
        self.manifest = make_manifest()
        self.manifest.to_csv(self.repo / MANIFEST, index=False)
        patcher = mock.patch.object(oot, "EXPECTED_MUNICIPALITIES", 100)  # the synthetic split has 100 municipalities
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, month: str, df: pd.DataFrame):
        df.to_csv(self.repo / PANEL / oot.PANEL_FILE.format(month=month), index=False)

    def write_all(self, mutate=None):
        for month in config.TEST_MONTHS:
            df = make_month(self.manifest)
            if mutate and month in mutate:
                df = mutate[month](df)
            self.write(month, df)

    def load(self, months=config.TEST_MONTHS):
        return oot.load_test_months(self.repo, months=months, panel_dir=PANEL, manifest_path=MANIFEST)

    def blocked_reasons(self, result, month):
        return " | ".join(next(b["reasons"] for b in result.blocked if b["month"] == month))

    def test_clean_months_all_pass(self):
        self.write_all()
        result = self.load()
        self.assertEqual(result.available, list(config.TEST_MONTHS))
        self.assertEqual(result.blocked, [])

    def test_sealed_labels_come_from_the_manifest_not_the_file(self):
        self.write_all()  # every row says "development" in the file
        for df in self.load().months.values():
            sealed = df.loc[df[config.SPLIT_COLUMN] == oot.SEALED, config.GROUP_COLUMN].nunique()
            self.assertEqual(sealed, 93)

    def test_missing_column_is_blocked(self):
        self.write_all({"202509": lambda d: d.drop(columns=["claim_count"])})
        result = self.load()
        self.assertNotIn("202509", result.months)
        self.assertIn("missing columns", self.blocked_reasons(result, "202509"))
        self.assertEqual(len(result.months), 4)  # the other months are unaffected

    def test_extra_column_is_blocked(self):
        self.write_all({"202510": lambda d: d.assign(note="x")})
        self.assertIn("unexpected columns", self.blocked_reasons(self.load(), "202510"))

    def test_empty_files_are_blocked(self):
        self.write_all()
        (self.repo / PANEL / oot.PANEL_FILE.format(month="202508")).write_text("")  # zero bytes
        self.write("202511", make_month(self.manifest).iloc[0:0])  # header only
        result = self.load()
        self.assertIn("empty", self.blocked_reasons(result, "202508"))
        self.assertIn("no data rows", self.blocked_reasons(result, "202511"))

    def test_missing_file_is_blocked(self):
        self.write_all()
        (self.repo / PANEL / oot.PANEL_FILE.format(month="202512")).unlink()
        self.assertIn("not found", self.blocked_reasons(self.load(), "202512"))

    def test_zero_or_negative_exposure_is_blocked(self):
        def zero_one(d):
            d = d.copy()
            d.loc[0, config.EXPOSURE_COLUMN] = 0
            return d
        self.write_all({"202508": zero_one})
        self.assertIn("not positive", self.blocked_reasons(self.load(), "202508"))

    def test_duplicate_cell_is_blocked(self):
        self.write_all({"202509": lambda d: pd.concat([d, d.iloc[[0]]], ignore_index=True)})
        self.assertIn("duplicate", self.blocked_reasons(self.load(), "202509"))

    def test_municipality_set_must_match_the_manifest(self):
        self.write_all({"202510": lambda d: d[d[config.GROUP_COLUMN] != "110005"],
                        "202511": lambda d: d.assign(**{config.GROUP_COLUMN: d[config.GROUP_COLUMN].replace("110005", "999999")})})
        result = self.load()
        self.assertIn("municipality set differs", self.blocked_reasons(result, "202510"))
        self.assertIn("1 absent, 1 unexpected", self.blocked_reasons(result, "202511"))

    def test_state_must_match_the_manifest(self):
        def swap_state(d):
            d = d.copy()
            d.loc[d[config.GROUP_COLUMN] == "110001", config.STATE_COLUMN] = "AC"
            return d
        self.write_all({"202512": swap_state})
        self.assertIn("differs from the manifest", self.blocked_reasons(self.load(), "202512"))

    def test_unknown_service_is_blocked(self):
        self.write_all({"202508": lambda d: d.assign(category="surgery")})
        self.assertIn("category", self.blocked_reasons(self.load(), "202508"))

    def test_rate_must_follow_the_grain_invariant(self):
        self.write_all({"202509": lambda d: d.assign(**{config.TARGET_COLUMN: 51.0})})
        self.assertIn("does not equal claim_count", self.blocked_reasons(self.load(), "202509"))

    def test_a_month_missing_a_whole_service_is_blocked(self):
        self.write_all({"202509": lambda d: d[d["category"] != "breast_imaging"]})
        reasons = self.blocked_reasons(self.load(), "202509")
        self.assertIn("do not carry all 5 services", reasons)
        self.assertIn("services absent from the month: ['breast_imaging']", reasons)

    def test_a_cell_missing_one_service_is_blocked(self):
        self.write_all({"202510": lambda d: d.drop(d.index[0])})
        self.assertIn("do not carry all 5 services", self.blocked_reasons(self.load(), "202510"))

    def test_a_small_state_missing_a_stratum_does_not_drop_the_month(self):
        # one state loses (60-69, Masculino) but other states still carry it: the pooled coverage holds
        def drop_in_one_state(d):
            return d[~((d[config.STATE_COLUMN] == "AC") & (d["age_bucket"] == "60-69") & (d["SEXO"] == "Masculino"))]
        self.write_all({"202511": drop_in_one_state})
        self.assertEqual(self.load().blocked, [])

    def test_a_missing_age_and_sex_stratum_is_blocked(self):
        self.write_all({"202511": lambda d: d[~((d["age_bucket"] == "60-69") & (d["SEXO"] == "Masculino"))]})
        reasons = self.blocked_reasons(self.load(), "202511")
        self.assertIn("strata are missing", reasons)
        self.assertIn("60-69", reasons)

    def test_the_unknown_age_bucket_may_be_absent(self):
        self.write_all({"202508": lambda d: d[d["age_bucket"] != "Unknown"]})
        self.assertEqual(self.load().blocked, [])

    def test_exposure_must_be_one_value_per_cell_across_services(self):
        def vary(d):
            d = d.copy()
            first = d[d["category"] == "radiotherapy"].index[0]
            d.loc[first, config.EXPOSURE_COLUMN] = 41
            d.loc[first, config.TARGET_COLUMN] = d.loc[first, "claim_count"] / 41 * 1000
            d.loc[first, "rate_per_link"] = d.loc[first, config.TARGET_COLUMN] / 1000
            return d
        self.write_all({"202512": vary})
        self.assertIn("different exposure in different services", self.blocked_reasons(self.load(), "202512"))

    def test_rate_per_link_is_validated(self):
        self.write_all({"202508": lambda d: d.assign(rate_per_link=0.5)})
        self.assertIn("rate_per_link * 1000", self.blocked_reasons(self.load(), "202508"))

    def test_the_manifest_must_hold_the_expected_municipalities_and_sealed_count(self):
        with mock.patch.object(oot, "EXPECTED_MUNICIPALITIES", 450):
            with self.assertRaisesRegex(ValueError, "expected 450"):
                self.load()
        lock = self.repo / config.SEALED_LOCK_PATH
        recorded = json.loads(lock.read_text(encoding="utf-8"))
        recorded["n_municipalities"] = 92
        lock.write_text(json.dumps(recorded), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "sealed-holdout lock records 92"):
            self.load()

    def test_only_test_months_are_ever_read(self):
        self.write_all()
        # a July file that is garbage must not matter: it is never opened
        (self.repo / PANEL / oot.PANEL_FILE.format(month=config.FIT_MONTH)).write_text("not,a,table\n\x00\x00")
        self.assertEqual(self.load().available, list(config.TEST_MONTHS))
        for month in (config.FIT_MONTH, "202506", "202601"):
            with self.assertRaises(ValueError):
                self.load(months=(month,))

    def test_manifest_with_the_wrong_sealed_count_is_refused(self):
        bad = self.manifest.copy()
        bad.loc[bad.index[7], config.SPLIT_COLUMN] = oot.DEVELOPMENT
        bad.to_csv(self.repo / MANIFEST, index=False)
        with self.assertRaises(ValueError):
            self.load()


def synthetic_frame(seed: int, municipalities: int = 60, sealed: int = 20) -> pd.DataFrame:
    """A small V2-shaped month: every municipality x service x age x sex cell, the last `sealed` municipalities sealed."""
    rng = np.random.default_rng(seed)
    base = dict(zip(config.SERVICES, (4.0, 2.0, 1.0, 6.0, 3.0)))
    rows = []
    for i in range(municipalities):
        split = oot.SEALED if i >= municipalities - sealed else oot.DEVELOPMENT
        cell_exposure = {(age, sex): int(rng.integers(20, 200)) for age in oot.AGE_BUCKETS[:5] for sex in oot.SEXES}  # one per cell
        for category in config.SERVICES:
            for age in oot.AGE_BUCKETS[:5]:
                for sex in oot.SEXES:
                    exposure = cell_exposure[(age, sex)]
                    claims = int(abs(base[category] * (1 + 0.2 * (sex == "Feminino")) + rng.normal(0, 0.5)) * exposure / 1000 + 0.5)
                    rate = claims / exposure * 1000  # the grain invariant, so the loader accepts the frame
                    rows.append({config.GROUP_COLUMN: f"{120000 + i}", config.STATE_COLUMN: STATES[i % 7],
                                 "category": category, "age_bucket": age, "SEXO": sex,
                                 config.EXPOSURE_COLUMN: exposure, "claim_count": claims, "rate_per_link": rate / 1000,
                                 config.TARGET_COLUMN: rate, config.SPLIT_COLUMN: split})
    return pd.DataFrame(rows)


class ScoringTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frame = synthetic_frame(0)
        cls.fit_df = frame[frame[config.SPLIT_COLUMN] == oot.DEVELOPMENT].reset_index(drop=True)
        cls.months = {"202508": synthetic_frame(1), "202509": synthetic_frame(2), "202510": synthetic_frame(3)}
        cls.predictors = oot.fit_candidates(cls.fit_df)
        cls.results = oot.score_months(cls.predictors, cls.months)

    def value(self, candidate, month, population=oot.ALL, service=oot.ALL, metric=config.PRIMARY_METRIC):
        r = self.results
        row = r[(r.candidate == candidate) & (r.month == month) & (r.population == population)
                & (r.service == service) & (r.metric == metric)]
        self.assertEqual(len(row), 1)
        return float(row["value"].iloc[0])

    def test_all_seven_candidates_are_scored_everywhere(self):
        self.assertEqual(set(self.results.candidate), {config.BENCHMARK, *oot.MODEL_CLASSES, decision_rule.AUTOML})
        self.assertEqual(set(self.results.month), {*self.months, oot.POOLED})
        self.assertEqual(set(self.results.population), set(oot.POPULATIONS))
        self.assertEqual(set(self.results.service), {oot.ALL, *config.SERVICES})
        self.assertEqual(set(self.results.metric), {config.PRIMARY_METRIC, *config.SECONDARY_METRICS})
        self.assertTrue(np.isfinite(self.results["value"]).all())

    def test_refitting_twice_gives_identical_numbers(self):
        again = oot.score_months(oot.fit_candidates(self.fit_df), self.months)
        pd.testing.assert_frame_equal(self.results, again)

    def test_pooled_primary_metric_is_the_exposure_weighted_mae_over_every_row(self):
        frames = pd.concat(self.months.values(), ignore_index=True)
        pred = self.predictors[config.BENCHMARK](frames)
        w = frames[config.EXPOSURE_COLUMN].to_numpy(float)
        expected = float(np.sum(w * np.abs(frames[config.TARGET_COLUMN].to_numpy(float) - pred)) / w.sum())
        self.assertAlmostEqual(self.value(config.BENCHMARK, oot.POOLED), expected, places=10)

    def test_populations_add_up_to_the_pooled_total(self):
        weight = {p: sum(df.loc[(df[config.SPLIT_COLUMN] == p) if p != oot.ALL else slice(None), config.EXPOSURE_COLUMN].sum()
                         for df in self.months.values()) for p in oot.POPULATIONS}
        for candidate in self.predictors:
            total = self.value(candidate, oot.POOLED) * weight[oot.ALL]
            parts = sum(self.value(candidate, oot.POOLED, population=p) * weight[p] for p in (oot.DEVELOPMENT, oot.SEALED))
            self.assertAlmostEqual(total, parts, places=6)

    def test_predictions_do_not_depend_on_the_scored_months_targets(self):
        month = self.months["202508"]
        altered = month.assign(**{config.TARGET_COLUMN: month[config.TARGET_COLUMN] * 3 + 1})
        for name, predict in self.predictors.items():
            np.testing.assert_array_equal(predict(month), predict(altered), err_msg=name)

    def test_decision_inputs_feed_the_decision_rule(self):
        monthly, pooled = oot.primary_inputs(self.results)
        self.assertEqual(set(monthly.columns), {"candidate", "month", "value"})
        self.assertEqual(len(monthly), 7 * len(self.months))
        decision = decision_rule.decide(monthly, pooled, decision_rule.load_rule())
        self.assertIsInstance(decision, dict)

    def test_the_fit_frame_must_be_development_only(self):
        with self.assertRaises(ValueError):
            oot.fit_candidates(synthetic_frame(0))  # carries sealed rows
        with self.assertRaises(KeyError):
            oot.fit_candidates(self.fit_df.drop(columns=[config.SPLIT_COLUMN]))

    def test_a_missing_automl_file_stops_the_run_unless_allowed(self):
        with mock.patch.object(config, "load_automl_candidate", return_value=None):
            with self.assertRaises(FileNotFoundError):
                oot.fit_candidates(self.fit_df)
            self.assertNotIn(decision_rule.AUTOML, oot.fit_candidates(self.fit_df, require_automl=False))

    def test_a_subset_with_no_rows_is_skipped(self):
        only_sealed = {"202508": synthetic_frame(1).query("split == 'sealed_holdout'")}
        result = oot.score_months(self.predictors, only_sealed)
        self.assertEqual(set(result.population), {oot.ALL, oot.SEALED})


if __name__ == "__main__":
    unittest.main()
