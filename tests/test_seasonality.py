"""Tests for the descriptive 2025 seasonality scan (src/final_model/seasonality.py).

The synthetic fixture is built here, so nothing reads `data/`, and CI can run this without
project data:
    python -m unittest discover -s tests -p test_seasonality.py

One contract test over the real panel runs only when the git-ignored 2025 panel exists.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import seasonality  # noqa: E402

MONTHS = seasonality.SEASONALITY_MONTHS
SERVICES = seasonality.SERVICES
STATES = ("AC", "AM", "PA")
CELL_EXPOSURE = 1_000_000.0


def make_panel(
    rate_fn,
    exposure=CELL_EXPOSURE,
    states=STATES,
    services=SERVICES,
    months=MONTHS,
    split="development",
):
    """A minimal panel with the real cross-join shape: one exposure per cell, shared by all rows.

    One municipality per state, one age bucket, one SEXO. Each cell emits one row per service with
    the same exposure value, exactly as the real panel copies a cell's exposure into each of the
    five `category` rows, so the raw/dedup ratio is `len(services)`.
    """
    rows = []
    for month_index, month in enumerate(months):
        for state_index, state in enumerate(states):
            municipality = f"{state_index:06d}"
            for service in services:
                rate = rate_fn(state, service, month_index)
                rows.append(
                    {
                        seasonality.MONTH_COLUMN: month,
                        seasonality.GROUP_COLUMN: municipality,
                        seasonality.STATE_COLUMN: state,
                        seasonality.CATEGORY_COLUMN: service,
                        seasonality.AGE_COLUMN: "<40",
                        seasonality.SEX_COLUMN: "Feminino",
                        seasonality.EXPOSURE_COLUMN: exposure,
                        seasonality.CLAIM_COUNT_COLUMN: int(
                            round(rate * exposure / 1000.0)
                        ),
                        seasonality.SPLIT_COLUMN: split,
                    }
                )
    return pd.DataFrame(rows)


def constant_panel():
    return make_panel(lambda state, service, month_index: 5.0)


def find_signal(signals, category, state=seasonality.ALL_STATE):
    matches = [
        record
        for record in signals
        if record["category"] == category and record["SG_UF_BENEFICIARIO"] == state
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"expected one signal for {category}/{state}, found {len(matches)}"
        )
    return matches[0]


def write_synthetic_outputs(panel):
    """Run the full writer on a synthetic panel and return its tmpdir, paths and frame.

    The caller owns the returned TemporaryDirectory and must clean it up.
    """
    monthly = seasonality.monthly_rates(panel)
    signals = seasonality.signal_vs_noise(monthly)
    service_records = seasonality._service_records(signals)
    state_records = [
        record
        for record in signals
        if record["SG_UF_BENEFICIARIO"] != seasonality.ALL_STATE
    ]
    index_table = seasonality.seasonal_index(monthly)
    october = seasonality.october_imaging_check(monthly)
    dev_monthly = seasonality.monthly_rates(
        panel.assign(**{seasonality.SPLIT_COLUMN: seasonality.DEVELOPMENT_SPLIT})
    )
    robustness = seasonality.development_robustness(monthly, dev_monthly)

    tmpdir = tempfile.TemporaryDirectory()
    root = Path(tmpdir.name)
    json_path, report_path, _ = seasonality.write_outputs(
        root,
        monthly,
        index_table,
        october,
        robustness,
        service_records,
        state_records,
        root / seasonality.SEASONALITY_FIGURE_PATH,
    )
    return tmpdir, root, json_path, report_path, monthly


class SeasonalityMathTests(unittest.TestCase):
    def test_rate_uses_deduplicated_exposure_not_the_fivefold_row_sum(self):
        panel = constant_panel()
        monthly = seasonality.monthly_rates(panel)
        row = monthly[
            (monthly[seasonality.MONTH_COLUMN] == MONTHS[0])
            & (monthly[seasonality.STATE_COLUMN] == seasonality.ALL_STATE)
            & (monthly[seasonality.CATEGORY_COLUMN] == SERVICES[0])
        ].iloc[0]

        dedup_exposure = len(STATES) * CELL_EXPOSURE
        self.assertAlmostEqual(row[seasonality.EXPOSURE_COLUMN], dedup_exposure)
        raw_row_sum = panel[panel[seasonality.MONTH_COLUMN] == MONTHS[0]][
            seasonality.EXPOSURE_COLUMN
        ].sum()
        self.assertAlmostEqual(raw_row_sum, len(SERVICES) * dedup_exposure)
        self.assertFalse(np.isclose(raw_row_sum, dedup_exposure))

        claim = row[seasonality.CLAIM_COUNT_COLUMN]
        self.assertAlmostEqual(
            row[seasonality.RATE_COLUMN], claim / dedup_exposure * 1000.0
        )
        # The raw-row rate would be exactly five times smaller.
        self.assertAlmostEqual(row[seasonality.RATE_COLUMN], 5.0)

    def test_state_rate_uses_deduplicated_exposure_not_the_fivefold_row_sum(self):
        panel = constant_panel()
        monthly = seasonality.monthly_rates(panel)
        state = STATES[0]
        row = monthly[
            (monthly[seasonality.MONTH_COLUMN] == MONTHS[0])
            & (monthly[seasonality.STATE_COLUMN] == state)
            & (monthly[seasonality.CATEGORY_COLUMN] == SERVICES[0])
        ].iloc[0]

        # A state has one cell per (month, municipality, age, SEXO), so its de-duplicated
        # exposure is the cell value; the raw rows still sum it once per service.
        self.assertAlmostEqual(row[seasonality.EXPOSURE_COLUMN], CELL_EXPOSURE)
        raw_row_sum = panel[
            (panel[seasonality.MONTH_COLUMN] == MONTHS[0])
            & (panel[seasonality.STATE_COLUMN] == state)
        ][seasonality.EXPOSURE_COLUMN].sum()
        self.assertAlmostEqual(raw_row_sum, len(SERVICES) * CELL_EXPOSURE)
        self.assertFalse(np.isclose(raw_row_sum, CELL_EXPOSURE))

        claim = row[seasonality.CLAIM_COUNT_COLUMN]
        self.assertAlmostEqual(
            row[seasonality.RATE_COLUMN], claim / CELL_EXPOSURE * 1000.0
        )
        self.assertAlmostEqual(row[seasonality.RATE_COLUMN], 5.0)

    def test_zero_claim_month_is_reported_as_observed_zero_and_never_dropped(self):
        zero_service = SERVICES[1]
        panel = make_panel(
            lambda state, service, month_index: (
                0.0 if service == zero_service and month_index == 3 else 5.0
            )
        )
        monthly = seasonality.monthly_rates(panel)
        rows = monthly[
            (monthly[seasonality.CATEGORY_COLUMN] == zero_service)
            & (monthly[seasonality.STATE_COLUMN] == seasonality.ALL_STATE)
        ]
        self.assertEqual(len(rows), len(MONTHS))
        self.assertEqual(set(rows[seasonality.MONTH_COLUMN]), set(MONTHS))
        zero = rows[rows[seasonality.MONTH_COLUMN] == MONTHS[3]].iloc[0]
        self.assertEqual(zero[seasonality.CLAIM_COUNT_COLUMN], 0.0)
        self.assertEqual(zero[seasonality.RATE_COLUMN], 0.0)
        self.assertEqual(zero[seasonality.INDEX_COLUMN], 0.0)
        self.assertGreater(zero[seasonality.EXPECTED_COUNT_COLUMN], 0.0)

    def test_index_equals_rate_over_pooled_annual_rate(self):
        monthly = seasonality.monthly_rates(constant_panel())
        for category, group in monthly[
            monthly[seasonality.STATE_COLUMN] == seasonality.ALL_STATE
        ].groupby(seasonality.CATEGORY_COLUMN, observed=True):
            pooled = (
                group[seasonality.CLAIM_COUNT_COLUMN].sum()
                / group[seasonality.EXPOSURE_COLUMN].sum()
                * 1000.0
            )
            np.testing.assert_allclose(
                group[seasonality.INDEX_COLUMN], group[seasonality.RATE_COLUMN] / pooled
            )
            # A constant rate is its own annual average.
            np.testing.assert_allclose(group[seasonality.INDEX_COLUMN], 1.0)

    def test_seasonal_index_wide_table_matches_the_long_frame(self):
        monthly = seasonality.monthly_rates(constant_panel())
        table = seasonality.seasonal_index(monthly)
        self.assertEqual(list(table.index), list(SERVICES))
        self.assertEqual(tuple(table.columns), tuple(MONTHS))
        np.testing.assert_allclose(table.to_numpy(dtype=float), 1.0)

    def test_x2_is_the_sum_of_squared_z(self):
        monthly = seasonality.monthly_rates(constant_panel())
        signals = seasonality.signal_vs_noise(monthly)
        for record in signals:
            if record["status"] != "ok":
                continue
            group = monthly[
                (monthly[seasonality.CATEGORY_COLUMN] == record["category"])
                & (monthly[seasonality.STATE_COLUMN] == record["SG_UF_BENEFICIARIO"])
            ]
            self.assertAlmostEqual(
                record["x2"],
                float((group[seasonality.Z_COLUMN] ** 2).sum()),
                places=9,
            )
            self.assertAlmostEqual(record["phi"], record["x2"] / record["df"])

    def test_insufficient_expected_count_series_withholds_x2_phi_and_p(self):
        # A single claim in one month over a large exposure sits far below the floor.
        panel = make_panel(
            lambda state, service, month_index: (
                0.001 if (service == SERVICES[0] and month_index == 0) else 0.0
            )
        )
        monthly = seasonality.monthly_rates(panel)
        record = find_signal(seasonality.signal_vs_noise(monthly), SERVICES[0])
        self.assertEqual(record["status"], "insufficient_expected_count")
        self.assertLess(record["min_expected_count"], seasonality.MIN_EXPECTED_COUNT)
        self.assertIsNone(record["x2"])
        self.assertIsNone(record["phi"])
        self.assertIsNone(record["p_value"])
        # Descriptive rates are still present and the verdict says so.
        self.assertIn(
            "only the descriptive monthly rates", seasonality.verdict_text(record)
        )

    def test_constant_rate_poisson_null_has_phi_near_one(self):
        baseline = constant_panel()
        panel = baseline.copy()
        rng = np.random.default_rng(0)
        panel[seasonality.CLAIM_COUNT_COLUMN] = rng.poisson(
            int(baseline.iloc[0][seasonality.CLAIM_COUNT_COLUMN]), len(panel)
        )
        monthly = seasonality.monthly_rates(panel)
        for service in SERVICES:
            record = find_signal(seasonality.signal_vs_noise(monthly), service)
            self.assertEqual(record["status"], "ok")
            self.assertTrue(
                0.2 < record["phi"] < 5.0,
                f"{service} phi {record['phi']} is not near 1 for a Poisson draw",
            )

    def test_planted_seasonal_signal_gives_phi_far_above_one(self):
        panel = make_panel(
            lambda state, service, month_index: (
                10.0 * (1.0 + 0.8 * np.cos(2.0 * np.pi * month_index / len(MONTHS)))
            )
        )
        monthly = seasonality.monthly_rates(panel)
        for service in SERVICES:
            record = find_signal(seasonality.signal_vs_noise(monthly), service)
            self.assertGreater(record["phi"], 50.0)

    def test_october_imaging_check_reports_the_band_and_a_verdict(self):
        panel = make_panel(
            lambda state, service, month_index: 20.0 if month_index == 9 else 10.0
        )
        monthly = seasonality.monthly_rates(panel)
        check = seasonality.october_imaging_check(monthly)
        self.assertEqual(check["reference_month"], seasonality.OCTOBER)
        self.assertLess(check["band_lower_per_1000"], check["band_center_per_1000"])
        self.assertLess(check["band_center_per_1000"], check["band_upper_per_1000"])
        self.assertGreater(check["x2_contribution"], 0.0)
        # A 2x October rate sits above the band by construction.
        self.assertTrue(check["clears_noise_band"])

    def test_october_imaging_check_ranks_october_and_shares_out_the_series_x2(self):
        panel = make_panel(
            lambda state, service, month_index: 20.0 if month_index == 9 else 10.0
        )
        check = seasonality.october_imaging_check(seasonality.monthly_rates(panel))
        # October is the only elevated month, so nothing outranks it.
        self.assertEqual(check["index_rank"], 1)
        self.assertEqual(check["n_months_ranked"], len(MONTHS))
        self.assertAlmostEqual(sum(check["month_x2_share"].values()), 1.0, places=9)
        self.assertAlmostEqual(
            check["x2_share"],
            check["month_x2_share"][check["reference_month"]],
            places=12,
        )
        self.assertGreater(check["x2_share"], 0.0)

    def test_index_in_rate_units_converts_the_index_onto_the_band_axis(self):
        index_table = pd.DataFrame(
            {"202501": [1.0, 1.2], "202502": [0.8, 1.1]},
            index=[seasonality.IMAGING_SERVICE, "biopsy_diagnostic"],
        )
        series = seasonality.index_in_rate_units(
            index_table, seasonality.IMAGING_SERVICE, 10.0
        )
        np.testing.assert_allclose(series, [10.0, 8.0])
        # Rate units, not index units: the curve straddles the band center, not 1.0.
        self.assertGreater(series.min(), 1.0)

    def test_plotted_october_point_matches_the_reported_rate_and_the_band_center(self):
        panel = make_panel(
            lambda state, service, month_index: 20.0 if month_index == 9 else 10.0
        )
        monthly = seasonality.monthly_rates(panel)
        index_table = seasonality.seasonal_index(monthly)
        october = seasonality.october_imaging_check(monthly)
        series = seasonality.index_in_rate_units(
            index_table, october["category"], october["band_center_per_1000"]
        )
        october_x = list(index_table.columns).index(october["reference_month"])
        # The plotted October point is the reported rate, so dot, null and band share one axis.
        self.assertAlmostEqual(series[october_x], october["rate_per_1000"], places=9)

    def test_cell_exposure_raises_on_a_non_constant_cell(self):
        panel = constant_panel()
        mask = (
            (panel[seasonality.MONTH_COLUMN] == MONTHS[0])
            & (panel[seasonality.GROUP_COLUMN] == "000000")
            & (panel[seasonality.AGE_COLUMN] == "<40")
            & (panel[seasonality.SEX_COLUMN] == "Feminino")
        )
        panel.loc[panel.index[mask][0], seasonality.EXPOSURE_COLUMN] *= 3
        with self.assertRaises(ValueError):
            seasonality.cell_exposure(panel)

    def test_monthly_rates_raises_on_a_dropped_month(self):
        panel = constant_panel()
        dropped = panel[panel[seasonality.MONTH_COLUMN] != MONTHS[5]]
        with self.assertRaises(ValueError):
            seasonality.monthly_rates(dropped)

    def test_development_robustness_returns_one_record_per_service(self):
        full = seasonality.monthly_rates(constant_panel())
        dev = seasonality.monthly_rates(
            constant_panel().assign(
                **{seasonality.SPLIT_COLUMN: seasonality.DEVELOPMENT_SPLIT}
            )
        )
        records = seasonality.development_robustness(full, dev)
        self.assertEqual([record["category"] for record in records], list(SERVICES))
        for record in records:
            self.assertAlmostEqual(record["annual_rate_relative_deviation"], 0.0)
            self.assertAlmostEqual(record["max_monthly_index_deviation"], 0.0)

    def test_verdict_wording_is_proportional_to_effect_size_and_bounds_tiny_p(self):
        def ok_record(ratio, phi, p_value):
            return {
                "category": "radiotherapy",
                "status": "ok",
                "observed_to_noise_sd_ratio": ratio,
                "phi": phi,
                "p_value": p_value,
            }

        well = seasonality.verdict_text(ok_record(17.85, 321.74, 0.0))
        modest = seasonality.verdict_text(ok_record(2.66, 7.0, 5.58e-12))
        boundary = seasonality.verdict_text(ok_record(1.4983282532302042, 2.23, 0.0105))
        within = seasonality.verdict_text(ok_record(1.42, 2.01, 0.0233))

        self.assertIn("move well beyond", well)
        self.assertIn("move modestly beyond", modest)
        # 1.4983 reports as 1.50, so the label must match the reported number at the 1.5 boundary.
        self.assertIn("move modestly beyond", boundary)
        self.assertIn("ratio 1.50", boundary)
        self.assertIn("move within", within)
        self.assertNotIn("well beyond", within)
        # A p below the floor is shown as a bound, never as a false `p = 0`.
        self.assertIn("chi-square p < 1e-300", well)
        self.assertNotIn("p = 0", well)

    def test_written_json_never_emits_infinity_or_nan_tokens(self):
        # A state-series with zero claims in every month drives its noise SD to zero; that ratio
        # used to serialize as a bare `Infinity`, which every strict JSON parser rejects. Zeroing
        # one state (not one whole service) keeps the service-grain robustness check valid.
        zero_service = SERVICES[1]
        zero_state = STATES[0]
        panel = make_panel(
            lambda state, service, month_index: (
                0.0 if (service == zero_service and state == zero_state) else 5.0
            )
        )
        self.assertIsNone(
            find_signal(
                seasonality.signal_vs_noise(seasonality.monthly_rates(panel)),
                zero_service,
                state=zero_state,
            )["observed_to_noise_sd_ratio"]
        )
        tmpdir, _, json_path, _, _ = write_synthetic_outputs(panel)
        self.addCleanup(tmpdir.cleanup)
        text = json_path.read_text(encoding="utf-8")
        # `json.loads` accepts the non-standard tokens, so assert on the raw text.
        self.assertNotIn("Infinity", text)
        self.assertNotIn("NaN", text)
        payload = json.loads(text)
        zero_record = next(
            record
            for record in payload["state_signal"]
            if record["category"] == zero_service
            and record["SG_UF_BENEFICIARIO"] == zero_state
        )
        self.assertIsNone(zero_record["observed_to_noise_sd_ratio"])

    def test_persisted_monthly_frame_has_twelve_months_per_series_and_matches_the_rates(
        self,
    ):
        panel = make_panel(lambda state, service, month_index: 5.0 + month_index)
        tmpdir, _, json_path, _, monthly = write_synthetic_outputs(panel)
        self.addCleanup(tmpdir.cleanup)
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        records = payload["monthly_rates"]["values"]
        self.assertEqual(len(records), len(monthly))
        frame = pd.DataFrame(records)
        for _, group in frame.groupby(
            [seasonality.CATEGORY_COLUMN, seasonality.STATE_COLUMN], observed=True
        ):
            self.assertEqual(len(group), len(MONTHS))
            self.assertEqual(set(group[seasonality.MONTH_COLUMN]), set(MONTHS))

        merged = frame.merge(
            monthly,
            on=[
                seasonality.MONTH_COLUMN,
                seasonality.CATEGORY_COLUMN,
                seasonality.STATE_COLUMN,
            ],
            suffixes=("_json", ""),
            validate="one_to_one",
        )
        self.assertEqual(len(merged), len(monthly))
        for column in (
            seasonality.RATE_COLUMN,
            seasonality.EXPECTED_COUNT_COLUMN,
            seasonality.INDEX_COLUMN,
        ):
            np.testing.assert_allclose(
                merged[f"{column}_json"], merged[column], rtol=0, atol=1e-12
            )

    def test_report_states_the_verdict_thresholds_and_names_the_driver(self):
        panel = make_panel(
            lambda state, service, month_index: 20.0 if month_index == 9 else 10.0
        )
        tmpdir, _, _, report_path, _ = write_synthetic_outputs(panel)
        self.addCleanup(tmpdir.cleanup)
        report = report_path.read_text(encoding="utf-8")
        self.assertIn("What drives the breast-imaging headline", report)
        self.assertIn("reporting lag", report)
        self.assertIn("well beyond", report)
        self.assertIn("modestly beyond", report)
        self.assertIn("within", report)
        self.assertIn("monthly_rates", report)
        self.assertIn(seasonality.VERDICT_CLOSING, report)


class LoadPanelTests(unittest.TestCase):
    def _write_panel(self, frame):
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        root = Path(tmpdir.name)
        path = root / seasonality.PANEL_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
        return root

    def test_missing_file_raises_with_the_build_hint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(FileNotFoundError) as ctx:
                seasonality.load_panel(Path(tmpdir))
            self.assertIn("pixi run build-panel-v2-2025", str(ctx.exception))

    def test_full_shape_loads(self):
        panel = make_panel(
            lambda state, service, month_index: 5.0, states=seasonality.NORTH_STATES
        )
        root = self._write_panel(panel)
        loaded = seasonality.load_panel(root)
        self.assertEqual(len(loaded), len(panel))

    def test_missing_month_raises(self):
        panel = make_panel(
            lambda state, service, month_index: 5.0, states=seasonality.NORTH_STATES
        )
        dropped = panel[panel[seasonality.MONTH_COLUMN] != MONTHS[7]]
        root = self._write_panel(dropped)
        with self.assertRaises(ValueError):
            seasonality.load_panel(root)

    def test_negative_count_raises(self):
        panel = make_panel(
            lambda state, service, month_index: 5.0, states=seasonality.NORTH_STATES
        )
        panel.loc[panel.index[0], seasonality.CLAIM_COUNT_COLUMN] = -1
        root = self._write_panel(panel)
        with self.assertRaises(ValueError):
            seasonality.load_panel(root)


PANEL_FILE = seasonality.config.REPO_ROOT / seasonality.PANEL_PATH


@unittest.skipUnless(PANEL_FILE.exists(), "git-ignored 2025 panel is not built")
class RealPanelContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame = seasonality.load_panel()
        cls.monthly = seasonality.monthly_rates(cls.frame)

    def test_frozen_shape(self):
        self.assertEqual(
            tuple(sorted(self.frame[seasonality.MONTH_COLUMN].unique())), tuple(MONTHS)
        )
        self.assertEqual(
            tuple(sorted(self.frame[seasonality.CATEGORY_COLUMN].unique())),
            tuple(sorted(SERVICES)),
        )
        self.assertEqual(
            tuple(sorted(self.frame[seasonality.STATE_COLUMN].unique())),
            tuple(sorted(seasonality.NORTH_STATES)),
        )
        self.assertEqual(
            len(self.monthly),
            len(MONTHS)
            * (len(SERVICES) + len(seasonality.NORTH_STATES) * len(SERVICES)),
        )

    def test_service_signal_columns_and_october_check(self):
        signals = seasonality.signal_vs_noise(self.monthly)
        service_signal = [
            record
            for record in signals
            if record["SG_UF_BENEFICIARIO"] == seasonality.ALL_STATE
        ]
        self.assertEqual(len(service_signal), len(SERVICES))
        check = seasonality.october_imaging_check(self.monthly)
        self.assertEqual(check["category"], seasonality.IMAGING_SERVICE)
        self.assertEqual(check["reference_month"], seasonality.OCTOBER)


if __name__ == "__main__":
    unittest.main()
