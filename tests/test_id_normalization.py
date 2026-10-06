"""Data-free tests for municipality-identifier normalization (#241).

Every fixture is literal, so nothing reads `data/` or the network and CI runs the same command a
developer runs:

    pixi run -e dashboard test-invariants

Two normalizers exist on purpose and this module pins both, plus the documented difference between
them, so neither side can be "fixed" into the other by accident:

- `src/qa/artifact8_qa.py: normalize_municipality_id` is the comparison key. It pads to the
  canonical width, which is what makes a zero-padded IBGE export and an ANS code compare equal.
- `src/business/post_stratify_plan_potential.py: _normalize_identifier` mirrors the pipeline's
  normalizer (`notebooks/2_data_pipeline.ipynb`). It strips and drops a trailing `.0` but does
  *not* pad, because a join key must never be widened into a mapping the source did not state.

The defect class behind all of it: `110004` (int, from a `read_csv` with inferred dtypes) and
`"110004"` (str, from a `read_csv` with `dtype=str`) are unequal in Python, so a union of two
sealed-municipality sets counted 186 where it should have counted 93.
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "qa"))
sys.path.insert(0, str(ROOT / "src" / "business"))
sys.path.insert(0, str(ROOT / "dashboard" / "backend"))
import qa8_config as cfg  # noqa: E402
from artifact8_qa import normalize_municipality_id, normalized_id_set  # noqa: E402
from post_stratify_plan_potential import _normalize_identifier, _normalize_state  # noqa: E402
from app.ingest import MUNICIPIO_PATTERN  # noqa: E402

WIDTH = cfg.CANONICAL_MUNICIPALITY_ID_WIDTH

# The same municipality as every representation a real export of this project's data produced.
SAME_MUNICIPALITY = (110004, "110004", 110004.0, "110004.0", ' "110004" ', "  110004  ", "0110004", "00110004")


class CanonicalKeyTests(unittest.TestCase):
    def test_every_representation_collapses_to_one_key(self):
        keys = {normalize_municipality_id(value) for value in SAME_MUNICIPALITY}
        self.assertEqual(keys, {"110004"}, "the same municipality did not collapse to a single key")

    def test_an_unnormalized_union_really_does_double(self):
        """The test is only meaningful while normalization is load-bearing."""
        self.assertEqual(len({110004, "110004"}), 2)
        self.assertEqual(len({normalize_municipality_id(110004), normalize_municipality_id("110004")}), 1)

    def test_normalization_is_idempotent(self):
        for value in (*SAME_MUNICIPALITY, "1234567", "AC", "not-a-code"):
            with self.subTest(value=value):
                once = normalize_municipality_id(value)
                self.assertEqual(normalize_municipality_id(once), once)

    def test_a_short_code_is_padded_to_the_canonical_width(self):
        self.assertEqual(normalize_municipality_id("4"), "4".zfill(WIDTH))
        self.assertEqual(len(normalize_municipality_id("4")), WIDTH)

    def test_a_wider_code_is_left_alone_rather_than_conflated(self):
        """An IBGE code carrying its check digit has no padding to strip, so it stays distinct."""
        self.assertEqual(normalize_municipality_id("1100045"), "1100045")
        self.assertNotEqual(normalize_municipality_id("1100045"), normalize_municipality_id("110004"))

    def test_different_municipalities_stay_different(self):
        codes = ("110004", "110005", "120001", "1200010")
        self.assertEqual(len({normalize_municipality_id(code) for code in codes}), len(codes))

    def test_a_value_carrying_no_identifier_is_rejected_not_stringified(self):
        for empty in (None, "", "   ", float("nan"), pd.NA, *cfg.NULL_ID_TOKENS):
            with self.subTest(value=empty):
                self.assertIsNone(normalize_municipality_id(empty))

    def test_a_boolean_is_not_a_municipality_code(self):
        """`bool` is an `int` subclass, so a careless `isinstance` check would turn True into "1"."""
        self.assertIsNone(normalize_municipality_id(True))
        self.assertIsNone(normalize_municipality_id(False))

    def test_a_non_numeric_code_is_stripped_but_never_mapped(self):
        self.assertEqual(normalize_municipality_id("  AC  "), "AC")
        self.assertEqual(normalize_municipality_id("110004-X"), "110004-X")


class IdSetTests(unittest.TestCase):
    def test_mixed_representations_count_once_and_rejects_are_counted(self):
        ids, rejected = normalized_id_set([110004, "110004", "0110004", "", None, float("nan")])
        self.assertEqual(ids, {"110004"})
        self.assertEqual(rejected, 3)

    def test_a_reject_never_enters_the_set_as_a_string(self):
        ids, _ = normalized_id_set([float("nan"), None, ""])
        self.assertEqual(ids, set())

    def test_two_sources_of_the_same_93_compare_equal(self):
        """The 93-against-186 regression, reduced to its smallest form."""
        manifest = [110000 + index for index in range(93)]
        frame = [f"{110000 + index}" for index in range(93)]
        manifest_ids, _ = normalized_id_set(manifest)
        frame_ids, _ = normalized_id_set(frame)
        self.assertEqual(manifest_ids, frame_ids)
        self.assertEqual(len(manifest_ids | frame_ids), 93)
        self.assertEqual(len(set(manifest) | set(frame)), 186, "unnormalized, the same sets still double")


class PipelineNormalizerTests(unittest.TestCase):
    def test_representations_collapse_except_the_padded_one(self):
        series = pd.Series([110004, "110004", 110004.0, "110004.0", "  110004  "], dtype=object)
        self.assertEqual(set(_normalize_identifier(series)), {"110004"})

    def test_padding_is_deliberately_not_stripped(self):
        """The pipeline joins on the source's own key: widening it would invent a mapping.

        This is the one documented disagreement with the QA normalizer. Both behaviours are
        intended; this test exists so a change to either is a deliberate one.
        """
        padded = pd.Series(["0110004"], dtype=object)
        self.assertEqual(list(_normalize_identifier(padded)), ["0110004"])
        self.assertEqual(normalize_municipality_id("0110004"), "110004")

    def test_the_two_normalizers_agree_on_canonical_width_codes(self):
        codes = ["110004", "110005", "120001", "130260"]
        series = pd.Series(codes, dtype=object)
        self.assertEqual(
            list(_normalize_identifier(series)),
            [normalize_municipality_id(code) for code in codes],
        )

    def test_empty_and_nan_placeholders_become_na(self):
        series = pd.Series(["", "nan", "<NA>", None], dtype=object)
        self.assertTrue(_normalize_identifier(series).isna().all())

    def test_state_normalization_upper_cases_without_a_silent_fallback(self):
        series = pd.Series([" ac ", "Ro", "AM"], dtype=object)
        self.assertEqual(list(_normalize_state(series)), ["AC", "RO", "AM"])


class UploadBoundaryTests(unittest.TestCase):
    """The codes `POST /datasets` accepts are already canonical, so an upload needs no remapping.

    The validator takes 6 or 7 digits. A real IBGE code opens with its state code (11 to 53), so an
    accepted code never carries padding for the normalizer to strip, and the two agree on every
    code that gets through.
    """

    def test_an_accepted_code_is_unchanged_by_normalization(self):
        for code in ("110004", "130260", "530010", "1100045", "5300108"):
            with self.subTest(code=code):
                self.assertRegex(code, MUNICIPIO_PATTERN)
                self.assertEqual(normalize_municipality_id(code), code)

    def test_the_validator_rejects_the_widths_normalization_would_have_to_guess_at(self):
        for code in ("11000", "00110004", "", "110004.0", "AC"):
            with self.subTest(code=code):
                self.assertNotRegex(code, MUNICIPIO_PATTERN)

    def test_the_two_agree_on_every_code_an_upload_can_carry(self):
        """The validator takes 6 or 7 digits, and on real codes that is already the canonical key.

        The one shape where the validator and the normalizer would disagree is a 7-digit code
        padded from 6 (`0110004` passes the pattern but normalizes to `110004`). No IBGE code opens
        with a zero, so it cannot arise from a real export; it is pinned here so that if the pattern
        is ever widened, the consequence for the comparison key is visible rather than silent.
        """
        for state_prefix in ("11", "13", "15", "21", "35", "53"):
            for code in (f"{state_prefix}0004", f"{state_prefix}00045"):
                with self.subTest(code=code):
                    self.assertRegex(code, MUNICIPIO_PATTERN)
                    self.assertEqual(normalize_municipality_id(code), code)

        padded = "0110004"
        self.assertRegex(padded, MUNICIPIO_PATTERN)
        self.assertEqual(normalize_municipality_id(padded), "110004")


if __name__ == "__main__":
    unittest.main()
