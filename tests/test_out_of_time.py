"""Tests for the out-of-time month loader (src/final_model/out_of_time.py) on synthetic panel months.

Nothing here reads data/ or any real panel file:
    python -m unittest discover -s tests -p test_out_of_time.py
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import config  # noqa: E402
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
        for category in config.SERVICES[:2]:
            for age in ("<40", "70+"):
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
        self.manifest = make_manifest()
        self.manifest.to_csv(self.repo / MANIFEST, index=False)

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


if __name__ == "__main__":
    unittest.main()
