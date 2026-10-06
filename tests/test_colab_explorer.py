"""Tests for the Colab explorer (src/final_model/colab_explorer.py) on a synthetic fixture.

The fixture is built here, so nothing reads `data/` or the git-ignored prediction base, and CI can
run this without project data:
    python -m unittest discover -s tests -p test_colab_explorer.py

Widgets stay out of these tests: `build_explorer` is only exercised through its no-ipywidgets path,
so no notebook kernel is needed.
"""

import contextlib
import io
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import colab_explorer  # noqa: E402
import scoring  # noqa: E402

OBSERVED = scoring.EVIDENCE_TYPES[0]
DERIVED = scoring.EVIDENCE_TYPES[1]
PREDICTED = scoring.EVIDENCE_TYPES[2]
OOF = scoring.PREDICTION_ORIGINS[0]
SEALED = scoring.PREDICTION_ORIGINS[1]


def make_base():
    """Eight rows: two states, two municipalities each, two services, two ages, two sexes."""
    return pd.DataFrame(
        {
            "state": ["AC", "AC", "AC", "AC", "AM", "AM", "AM", "AM"],
            "municipality_code": [
                "01001",
                "01001",
                "01002",
                "01002",
                "02001",
                "02001",
                "02002",
                "02002",
            ],
            "municipality_name": ["M1", "M1", "M2", "M2", "M3", "M3", "M4", "M4"],
            "service": [
                "breast_imaging",
                "radiotherapy",
                "breast_imaging",
                "radiotherapy",
                "breast_imaging",
                "radiotherapy",
                "breast_imaging",
                "radiotherapy",
            ],
            "age_bucket": [
                "<40",
                "<40",
                "40-49",
                "40-49",
                "<40",
                "<40",
                "40-49",
                "40-49",
            ],
            "sex": [
                "Feminino",
                "Masculino",
                "Feminino",
                "Masculino",
                "Feminino",
                "Masculino",
                "Feminino",
                "Masculino",
            ],
            "exposure_active_beneficiaries": [100, 200, 300, 400, 500, 600, 700, 800],
            "observed_claim_count": [5, 30, 30, 20, 25, 90, 105, 40],
            "observed_rate_per_1000": [
                50.0,
                150.0,
                100.0,
                50.0,
                50.0,
                150.0,
                150.0,
                50.0,
            ],
            "predicted_rate_per_1000": [
                60.0,
                140.0,
                90.0,
                130.0,
                80.0,
                110.0,
                60.0,
                125.0,
            ],
            "predicted_expected_events": [
                6.0,
                28.0,
                27.0,
                52.0,
                40.0,
                66.0,
                42.0,
                100.0,
            ],
            "utilization_benchmark_gap": [0.0] * 8,
            "observed_evidence_type": [OBSERVED] * 8,
            "predicted_evidence_type": [PREDICTED] * 8,
            "prediction_origin": [OOF] * 4 + [SEALED] * 4,
        }
    )


class ColabExplorerTests(unittest.TestCase):
    def setUp(self):
        self.base = make_base()

    # --- validation and options ------------------------------------------------------------------
    def test_required_column_validation(self):
        colab_explorer.validate_prediction_base(self.base)  # complete base passes
        for column in (
            "state",
            "observed_claim_count",
            "observed_evidence_type",
            "prediction_origin",
        ):
            with self.subTest(column=column), self.assertRaises(ValueError):
                colab_explorer.validate_prediction_base(
                    self.base.drop(columns=[column])
                )
        with self.assertRaises(ValueError):
            colab_explorer.validate_prediction_base("not a frame")

    def test_available_values_order_and_leading_zero(self):
        self.assertEqual(
            colab_explorer.available_values(self.base, "state"), ("All", "AC", "AM")
        )
        municipalities = colab_explorer.available_values(self.base, "municipality_code")
        self.assertEqual(municipalities, ("All", "01001", "01002", "02001", "02002"))
        self.assertIn("01001", municipalities)  # the leading zero survives
        with self.assertRaises(ValueError):
            colab_explorer.available_values(self.base, "not_a_column")

    def test_municipality_options_labels_values_and_state_filter(self):
        options = colab_explorer.municipality_options(self.base)
        self.assertEqual(options[0], ("All", "All"))
        self.assertEqual(
            options[1:],
            (
                ("M1 (01001)", "01001"),
                ("M2 (01002)", "01002"),
                ("M3 (02001)", "02001"),
                ("M4 (02002)", "02002"),
            ),
        )
        self.assertEqual(
            options[1][1], "01001"
        )  # the value is the code text, leading zero kept
        self.assertEqual(
            colab_explorer.municipality_options(self.base, state="AM")[1:],
            (("M3 (02001)", "02001"), ("M4 (02002)", "02002")),
        )

    def test_municipality_options_falls_back_to_the_code_without_a_name(self):
        without_names = self.base.drop(columns=["municipality_name"])
        self.assertEqual(
            colab_explorer.municipality_options(without_names)[1:],
            (
                ("01001", "01001"),
                ("01002", "01002"),
                ("02001", "02001"),
                ("02002", "02002"),
            ),
        )
        blank = self.base.copy()
        blank["municipality_name"] = ""
        self.assertEqual(
            colab_explorer.municipality_options(blank)[1], ("01001", "01001")
        )
        missing = self.base.copy()
        missing.loc[missing["municipality_code"] == "01001", "municipality_name"] = None
        self.assertEqual(
            colab_explorer.municipality_options(missing)[1], ("01001", "01001")
        )

    # --- selection semantics ---------------------------------------------------------------------
    def test_select_rows_and_semantics_with_all_sentinel(self):
        self.assertEqual(len(colab_explorer.select_rows(self.base, {})), 8)
        self.assertEqual(len(colab_explorer.select_rows(self.base, {"state": "AC"})), 4)
        self.assertEqual(
            len(
                colab_explorer.select_rows(
                    self.base, {"state": "AC", "service": "breast_imaging"}
                )
            ),
            2,
        )
        # An "All"/None/"" value is the same as omitting the filter.
        for inactive in ("All", None, ""):
            with self.subTest(inactive=inactive):
                self.assertEqual(
                    len(
                        colab_explorer.select_rows(
                            self.base, {"state": "AC", "service": inactive}
                        )
                    ),
                    4,
                )
        # A leading-zero municipality code still matches.
        self.assertEqual(
            len(colab_explorer.select_rows(self.base, {"municipality_code": "01001"})),
            2,
        )

    # --- explore statuses ------------------------------------------------------------------------
    def test_explore_no_filter_returns_everything_with_a_chart(self):
        result = colab_explorer.explore(self.base)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.selection, {})
        self.assertEqual(len(result.rows), 8)
        self.assertEqual(len(result.table), 8)
        self.assertIsNotNone(result.figure)
        self.assertTrue(result.message)

    def test_explore_pinned_combination(self):
        result = colab_explorer.explore(self.base, state="AC", service="breast_imaging")
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.selection, {"state": "AC", "service": "breast_imaging"})
        self.assertEqual(len(result.rows), 2)
        self.assertIsNotNone(result.figure)

    def test_explore_empty_conjunction_explains_relaxations(self):
        result = colab_explorer.explore(
            self.base, state="AC", municipality_code="02001"
        )
        self.assertEqual(result.status, "empty")
        self.assertIsNone(result.figure)
        # Dropping state recovers the two AM 02001 rows; dropping municipality recovers the four AC rows.
        self.assertIn("drop state -> 2 row(s)", result.message)
        self.assertIn("drop municipality_code -> 4 row(s)", result.message)
        self.assertIn(
            "Relax municipality_code", result.message
        )  # the largest recovery is named
        self.assertEqual(len(result.table), 0)

    def test_explore_unknown_value_lists_alternatives(self):
        result = colab_explorer.explore(self.base, state="ZZ")
        self.assertEqual(result.status, "unknown_value")
        self.assertIsNone(result.figure)
        self.assertIn("state", result.message)
        self.assertIn("ZZ", result.message)
        self.assertIn("AC", result.message)

    # --- evidence labels -------------------------------------------------------------------------
    def test_evidence_badges_reads_the_enums(self):
        badges = colab_explorer.evidence_badges(self.base)
        self.assertEqual(badges["observed"], OBSERVED)
        self.assertEqual(badges["predicted"], PREDICTED)
        self.assertEqual(badges["origins"], (OOF, SEALED))

    def test_evidence_badges_fails_closed_on_a_corrupted_label(self):
        for column in (
            "observed_evidence_type",
            "predicted_evidence_type",
            "prediction_origin",
        ):
            broken = self.base.copy()
            broken.loc[broken.index[0], column] = "NOT_A_SCORING_LABEL"
            with self.subTest(column=column), self.assertRaises(ValueError):
                colab_explorer.evidence_badges(broken)
        # Two different valid labels for one column is also a failure.
        mixed = self.base.copy()
        mixed.loc[mixed.index[0], "predicted_evidence_type"] = DERIVED
        with self.assertRaises(ValueError):
            colab_explorer.evidence_badges(mixed)

    def test_table_and_legend_carry_the_base_labels_unchanged(self):
        frame = self.base.copy()
        frame["observed_evidence_type"] = DERIVED
        result = colab_explorer.explore(frame, state="AC")
        self.assertEqual(set(result.table["observed_evidence_type"]), {DERIVED})
        self.assertEqual(set(result.table["predicted_evidence_type"]), {PREDICTED})
        self.assertEqual(set(result.table["prediction_origin"]), {OOF})
        legend = [
            text.get_text() for text in result.figure.axes[0].get_legend().get_texts()
        ]
        self.assertEqual(legend, [DERIVED, PREDICTED])

    # --- chart -----------------------------------------------------------------------------------
    def test_grouping_priority(self):
        full = colab_explorer.build_bar_chart(self.base)
        self.assertEqual(
            [tick.get_text() for tick in full.axes[0].get_xticklabels()],
            ["breast_imaging", "radiotherapy"],
        )
        by_service = self.base[self.base["service"] == "breast_imaging"]
        chart = colab_explorer.build_bar_chart(by_service)
        self.assertEqual(
            [tick.get_text() for tick in chart.axes[0].get_xticklabels()],
            ["40-49", "<40"],  # group keys sort as text
        )
        pinned = self.base[
            (self.base["state"] == "AC")
            & (self.base["service"] == "breast_imaging")
            & (self.base["age_bucket"] == "<40")
            & (self.base["sex"] == "Feminino")
            & (self.base["municipality_code"] == "01001")
        ]
        single = colab_explorer.build_bar_chart(pinned)
        labels = [tick.get_text() for tick in single.axes[0].get_xticklabels()]
        self.assertEqual(len(labels), 1)
        self.assertIn("State=AC", labels[0])

    def test_bar_heights_are_the_exposure_weighted_rates(self):
        figure = colab_explorer.build_bar_chart(self.base)
        heights = [patch.get_height() for patch in figure.axes[0].patches]
        grouped = self.base.groupby("service", sort=True)
        exposure = grouped["exposure_active_beneficiaries"].sum()
        observed = grouped["observed_claim_count"].sum() / exposure * 1000
        predicted = grouped["predicted_expected_events"].sum() / exposure * 1000
        expected = list(observed) + list(predicted)
        self.assertEqual(len(heights), len(expected))
        for got, want in zip(heights, expected):
            self.assertAlmostEqual(got, want, places=9)
        # Sanity: the observed rate is not the unweighted mean of the row rates.
        row_rates = self.base[self.base["service"] == "breast_imaging"][
            "observed_rate_per_1000"
        ]
        self.assertNotAlmostEqual(heights[0], float(row_rates.mean()), places=3)

    def test_zero_exposure_group_is_zero_with_a_caption(self):
        frame = self.base[self.base["service"] == "breast_imaging"].copy()
        frame.loc[frame["age_bucket"] == "<40", "exposure_active_beneficiaries"] = 0
        figure = colab_explorer.build_bar_chart(frame)
        axis = figure.axes[0]
        labels = [tick.get_text() for tick in axis.get_xticklabels()]
        heights = [patch.get_height() for patch in axis.patches]
        zero_index = labels.index("<40")
        self.assertEqual(heights[zero_index], 0.0)
        self.assertEqual(heights[len(labels) + zero_index], 0.0)
        notes = " ".join(text.get_text() for text in figure.texts)
        self.assertIn("denominator", notes)

    # --- headless widget behaviour ---------------------------------------------------------------
    def test_build_explorer_without_widgets_returns_none_and_prints_fallback(self):
        original = sys.modules.get("ipywidgets", "__absent__")
        sys.modules["ipywidgets"] = None
        stdout = io.StringIO()
        try:
            with contextlib.redirect_stdout(stdout):
                view = colab_explorer.build_explorer(self.base)
        finally:
            del sys.modules["ipywidgets"]
            if original != "__absent__":
                sys.modules["ipywidgets"] = original
        self.assertIsNone(view)
        self.assertIn("explore(base)", stdout.getvalue())

    def test_importing_the_module_does_not_import_widgets(self):
        self.assertNotIn("ipywidgets", sys.modules)


if __name__ == "__main__":
    unittest.main()
