"""Data-free tests for the upload validator (#241), in dashboard/backend/app/ingest.py.

Every frame is built here, so nothing reads `data/`, no database is touched and no model is fit.
CI runs the same command a developer runs:

    pixi run -e dashboard test-invariants

`validate_frame` is the gate in front of `POST /datasets` and the `upload_month.py` CLI, so what it
refuses is the only thing standing between a hand-made CSV and the served numbers. Two things are
invariants: each documented rule rejects, and every rejection names the column, the offending row
and the rule, because the uploader is a person reading the message and fixing a file.

`validate_frame` collects errors rather than failing on the first one, so these tests assert on the
error that matters being *present*, not on it being the only one.
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard" / "backend"))
from app import domain, ingest  # noqa: E402
from app.confidentiality import FORBIDDEN_COLUMNS  # noqa: E402

MUNICIPIO = ingest.MUNICIPIO
STATE = ingest.STATE
EXPOSURE = ingest.EXPOSURE
CLAIM = ingest.CLAIM
RATE = ingest.RATE
MONTH = ingest.MONTH
MONTH_CODE = "202508"


def valid_rows(month=MONTH_CODE, codes=("110004", "110005")):
    """Two municipalities x two services, every rate consistent with claims over exposure."""
    rows = []
    for code in codes:
        for service in ("breast_imaging", "radiotherapy"):
            exposure, claims = 1000, 5
            rows.append(
                {
                    MUNICIPIO: code,
                    STATE: "AC",
                    "category": service,
                    "age_bucket": "40-49",
                    "SEXO": "Feminino",
                    EXPOSURE: exposure,
                    CLAIM: claims,
                    RATE: claims / exposure * ingest.RATE_SCALE,
                    MONTH: month,
                }
            )
    return rows


def frame(rows=None, **overrides):
    """A valid frame, optionally with `column=value` applied to its first row.

    Overrides are applied to the row dicts before the frame is built, so the column takes its dtype
    from the value: a fractional or non-numeric count must reach the validator as itself rather than
    be refused by pandas on assignment into an `int64` column.
    """
    built = [dict(row) for row in (valid_rows() if rows is None else rows)]
    built[0].update(overrides)
    return pd.DataFrame(built)


def one_row(**overrides):
    """A single-row frame, for sweeps where changing a key would collide with another row."""
    return frame(rows=valid_rows()[:1], **overrides)


def rejection(test, built):
    """Assert the frame is refused and hand back the error lines."""
    with test.assertRaises(ingest.IngestError) as caught:
        ingest.validate_frame(built)
    return caught.exception.errors


def names_a_row(errors, pattern="rows "):
    return any(pattern in error for error in errors)


class AcceptanceTests(unittest.TestCase):
    def test_a_valid_frame_passes_and_reports_its_month(self):
        validated, period_code = ingest.validate_frame(frame())
        self.assertEqual(period_code, MONTH_CODE)
        self.assertEqual(len(validated), 4)

    def test_the_optional_columns_are_accepted(self):
        built = frame()
        built[ingest.NAME] = "Município"
        built["rate_per_link"] = 0.5
        _, period_code = ingest.validate_frame(built)
        self.assertEqual(period_code, MONTH_CODE)

    def test_a_development_split_column_is_accepted(self):
        built = frame()
        built[ingest.SPLIT] = "development"
        _, period_code = ingest.validate_frame(built)
        self.assertEqual(period_code, MONTH_CODE)

    def test_a_zero_exposure_row_is_accepted(self):
        """Zero exposure is a real stratum with no beneficiaries, not a malformed row."""
        built = frame(**{EXPOSURE: 0, CLAIM: 0, RATE: 0.0})
        _, period_code = ingest.validate_frame(built)
        self.assertEqual(period_code, MONTH_CODE)

    def test_every_known_domain_value_is_accepted(self):
        sweeps = (
            (STATE, domain.NORTH_STATES),
            ("category", domain.SERVICES),
            ("age_bucket", domain.AGE_BUCKET_ORDER),
            ("SEXO", domain.SEXES),
        )
        for column, allowed in sweeps:
            for value in allowed:
                with self.subTest(column=column, value=value):
                    _, period_code = ingest.validate_frame(one_row(**{column: value}))
                    self.assertEqual(period_code, MONTH_CODE)


class RequiredShapeTests(unittest.TestCase):
    def test_a_missing_required_column_is_named(self):
        for column in ingest.REQUIRED_COLUMNS:
            with self.subTest(column=column):
                errors = rejection(self, frame().drop(columns=[column]))
                self.assertTrue(any(column in error for error in errors), errors)

    def test_an_empty_file_is_refused(self):
        errors = rejection(self, pd.DataFrame(columns=list(ingest.REQUIRED_COLUMNS)))
        self.assertTrue(any("no data rows" in error for error in errors), errors)

    def test_duplicate_keys_are_refused_and_located(self):
        built = pd.DataFrame(valid_rows() + valid_rows()[:1])
        errors = rejection(self, built)
        self.assertTrue(any("duplicate" in error for error in errors), errors)
        self.assertTrue(names_a_row(errors), errors)


class MonthTests(unittest.TestCase):
    def test_two_months_in_one_file_are_refused(self):
        built = pd.DataFrame(valid_rows() + valid_rows(month="202509", codes=("120001",)))
        errors = rejection(self, built)
        self.assertTrue(any("single reference_month" in error for error in errors), errors)

    def test_a_malformed_month_is_refused(self):
        for bad in ("2025", "20250832", "202513", "202500", "180001", "not-a-month"):
            with self.subTest(month=bad):
                with self.assertRaises(ValueError):
                    ingest.normalize_month(bad)

    def test_a_malformed_month_in_a_frame_is_refused(self):
        errors = rejection(self, frame(**{MONTH: "202513"}))
        self.assertTrue(any(MONTH in error for error in errors), errors)

    def test_a_month_is_read_through_its_digits(self):
        self.assertEqual(ingest.normalize_month("2025-08"), MONTH_CODE)
        self.assertEqual(ingest.normalize_month(202508), MONTH_CODE)

    def test_the_month_label_does_not_depend_on_the_locale(self):
        self.assertEqual(ingest.month_label("202508"), "August 2025")
        self.assertEqual(ingest.month_label("202501"), "January 2025")
        self.assertEqual(ingest.month_label("202512"), "December 2025")

    def test_the_default_origin_follows_the_pre_registered_window(self):
        from final_model.config import TEST_MONTHS

        for month in TEST_MONTHS:
            with self.subTest(month=month):
                self.assertEqual(ingest.default_prediction_origin(month), "OUT_OF_TIME")
        self.assertEqual(ingest.default_prediction_origin("202507"), "OPERATIONAL")
        self.assertEqual(ingest.default_prediction_origin("202601"), "OPERATIONAL")


class CountAndRateTests(unittest.TestCase):
    def test_a_negative_count_is_refused_and_located(self):
        for column in (EXPOSURE, CLAIM):
            with self.subTest(column=column):
                errors = rejection(self, frame(**{column: -1}))
                self.assertTrue(any(column in error and "negative" in error for error in errors), errors)
                self.assertTrue(names_a_row(errors), errors)

    def test_a_fractional_count_is_refused(self):
        """A fraction would be truncated on write, which would quietly break the rate invariant."""
        for column in (EXPOSURE, CLAIM):
            with self.subTest(column=column):
                errors = rejection(self, frame(**{column: 2.5}))
                self.assertTrue(any(column in error and "whole number" in error for error in errors), errors)

    def test_a_non_numeric_count_is_refused(self):
        errors = rejection(self, frame(**{EXPOSURE: "many"}))
        self.assertTrue(any(EXPOSURE in error and "non-numeric" in error for error in errors), errors)

    def test_a_negative_rate_is_refused(self):
        errors = rejection(self, frame(**{RATE: -0.1}))
        self.assertTrue(any(RATE in error and "negative" in error for error in errors), errors)

    def test_a_rate_that_contradicts_the_counts_is_refused(self):
        errors = rejection(self, frame(**{RATE: 99.0}))
        self.assertTrue(any(RATE in error and CLAIM in error for error in errors), errors)
        self.assertTrue(names_a_row(errors), errors)

    def test_a_rate_within_the_rounding_tolerance_is_accepted(self):
        built = frame()
        built.loc[0, RATE] = built.loc[0, CLAIM] / built.loc[0, EXPOSURE] * ingest.RATE_SCALE + 5e-4
        _, period_code = ingest.validate_frame(built)
        self.assertEqual(period_code, MONTH_CODE)


class DomainTests(unittest.TestCase):
    def test_an_unknown_domain_value_is_refused_and_located(self):
        for column, bad, label in (
            (STATE, "SP", "state"),
            ("category", "dentistry", "service"),
            ("age_bucket", "45-55", "age bucket"),
            ("SEXO", "F", "sex"),
        ):
            with self.subTest(column=column):
                errors = rejection(self, frame(**{column: bad}))
                self.assertTrue(any(label in error and bad in error for error in errors), errors)
                self.assertTrue(names_a_row(errors), errors)

    def test_a_state_outside_the_north_region_is_refused(self):
        """The project's geographic scope is the North Region; anything else is out of scope."""
        errors = rejection(self, frame(**{STATE: "MG"}))
        self.assertTrue(any(STATE in error for error in errors), errors)

    def test_a_malformed_municipality_code_is_refused_and_located(self):
        for bad in ("AC1", "11000", "00110004", "110004.0"):
            with self.subTest(code=bad):
                errors = rejection(self, frame(**{MUNICIPIO: bad}))
                self.assertTrue(any(MUNICIPIO in error and "digit code" in error for error in errors), errors)
                self.assertTrue(names_a_row(errors), errors)


class BoundaryTests(unittest.TestCase):
    def test_a_partner_confidential_column_is_refused(self):
        for column in sorted(FORBIDDEN_COLUMNS):
            with self.subTest(column=column):
                built = frame()
                built[column] = 0.5
                errors = rejection(self, built)
                self.assertTrue(any(column in error for error in errors), errors)

    def test_sealed_holdout_rows_are_refused(self):
        """The sealed municipalities were spent once; an upload may never reintroduce them."""
        built = frame()
        built[ingest.SPLIT] = "development"
        built.loc[0, ingest.SPLIT] = ingest.SEALED
        errors = rejection(self, built)
        self.assertTrue(any(ingest.SPLIT in error for error in errors), errors)
        self.assertTrue(names_a_row(errors), errors)


class ReadFrameTests(unittest.TestCase):
    def test_a_leading_zero_on_the_code_survives_the_read(self):
        """Read as text, never inferred: an inferred dtype drops the zero and changes the key."""
        csv = f"{MUNICIPIO},{MONTH}\n0110004,202508\n".encode()
        read = ingest.read_frame(csv)
        self.assertEqual(read[MUNICIPIO].iloc[0], "0110004")
        self.assertEqual(read[MONTH].iloc[0], "202508")

    def test_an_unreadable_file_is_refused_readably(self):
        """A parse failure arrives as an IngestError with a reason, not as a raw pandas traceback."""
        for name, payload in (("an empty file", b""), ("an unclosed quote", b'a,b\n"unclosed,2\n')):
            with self.subTest(payload=name):
                with self.assertRaises(ingest.IngestError) as caught:
                    ingest.read_frame(payload)
                self.assertTrue(caught.exception.errors)
                self.assertIn("could not read the CSV", caught.exception.errors[0])

    def test_a_round_trip_through_the_reader_validates(self):
        built = frame()
        csv = built.to_csv(index=False).encode()
        _, period_code = ingest.validate_frame(ingest.read_frame(csv))
        self.assertEqual(period_code, MONTH_CODE)


if __name__ == "__main__":
    unittest.main()
