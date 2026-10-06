"""Data-free tests for the temporal forecasting extension (`comparison-autoetl-arima`).

Everything here is synthetic: no panel, no validation/final data, so CI runs the same command a
developer runs.
    python -m unittest discover -s tests -p test_temporal.py
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from temporal import (  # noqa: E402
    diagnostics,
    evaluate,
    gate,
    global_models,
    metrics,
    models,
    panel,
    protocol,
    report,
    robustness,
    splits,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_multi_year_panel as multiyear  # noqa: E402
import build_panel_v2_multi as multiyear_v2  # noqa: E402


def _synthetic_series(series_count=2, months=8):
    index = pd.Index(
        [(uf, "breast_imaging", "40-49", "Feminino") for uf in ("AC", "RO")[:series_count]]
    )
    cols = [f"2025{m:02d}" for m in range(1, months + 1)]
    rates = pd.DataFrame(np.linspace(5, 15, len(index) * len(cols)).reshape(len(index), len(cols)), index=index, columns=cols)
    exposure = pd.DataFrame(100.0, index=index, columns=cols)
    return rates, exposure


class ProtocolTests(unittest.TestCase):
    def test_decided_defaults(self):
        p = protocol.Protocol()
        self.assertEqual(p.horizon, 1)
        self.assertEqual(p.step, 1)
        self.assertEqual(p.series_keys, tuple(protocol.SERIES_KEYS))
        self.assertEqual(p.final_months, ("202512",))

    def test_unfrozen_blocks_validation_and_final(self):
        p = protocol.Protocol()
        self.assertFalse(p.is_frozen())
        p.assert_stage_allowed("e0")
        p.assert_stage_allowed("e1")
        for stage in ("e2", "e5", "final"):
            with self.assertRaises(protocol.ProtocolError):
                p.assert_stage_allowed(stage)


class PanelTests(unittest.TestCase):
    def test_pooling_is_exposure_weighted(self):
        rows = [
            {"reference_month": "202501", "CD_MUNICIPIO_BENEFICIARIO": "1", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", protocol.EXPOSURE_COLUMN: 100, protocol.CLAIM_COUNT_COLUMN: 1},
            {"reference_month": "202501", "CD_MUNICIPIO_BENEFICIARIO": "2", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", protocol.EXPOSURE_COLUMN: 300, protocol.CLAIM_COUNT_COLUMN: 3},
        ]
        series = panel.build_series_panel(pd.DataFrame(rows))
        row = series.iloc[0]
        self.assertEqual(row[protocol.EXPOSURE_COLUMN], 400)
        self.assertAlmostEqual(row[protocol.TARGET_COLUMN], 10.0)

    def test_origin_weights(self):
        _, exposure = _synthetic_series()
        weights = panel.origin_weights(exposure, "202501")
        self.assertTrue((weights == 100.0).all())


class SplitsTests(unittest.TestCase):
    def test_windows_are_chronological_and_disjoint(self):
        windows = splits.build_windows(protocol.Protocol())
        targets = [w.target_months[0] for w in windows]
        self.assertEqual(targets, sorted(targets))
        for w in windows:
            self.assertNotIn(w.target_months[0], w.train_months)
            self.assertEqual(w.origin_month, w.train_months[-1])
        final = [w for w in windows if w.partition == "final"][0]
        self.assertEqual((final.origin_month, final.target_months), ("202511", ("202512",)))


class ModelsTests(unittest.TestCase):
    def test_benchmark_is_pooled_and_local_models_fall_back(self):
        rates, exposure = _synthetic_series()
        forecasts = models.forecast_all(rates, exposure, protocol.Protocol())
        for name in models.MAIN_ROUND:
            self.assertIn(name, forecasts)
            self.assertTrue(forecasts[name].values.notna().all(), name)
        # benchmark equals the exposure-weighted pooled rate
        expected = pd.Series((exposure * rates).sum(axis=1) / exposure.sum(axis=1), index=rates.index)
        self.assertTrue(np.allclose(forecasts[models.BENCHMARK].values, expected))

    def test_sanitize(self):
        self.assertTrue(np.isnan(models._sanitize(np.nan, 10.0, 5.0)))
        self.assertEqual(models._sanitize(-1.0, 10.0, None), 0.0)
        self.assertTrue(np.isnan(models._sanitize(100.0, 10.0, 5.0)))


class MetricsTests(unittest.TestCase):
    def test_wmae_and_improvement(self):
        y = pd.Series([10.0, 20.0])
        f = pd.Series([11.0, 18.0])
        b = pd.Series([9.0, 21.0])
        w = pd.Series([1.0, 3.0])
        self.assertAlmostEqual(metrics.pooled_wmae(y, f, w), (1 * 1 + 3 * 2) / 4)
        self.assertAlmostEqual(metrics.relative_improvement(2.0, 1.5), 0.25)

    def test_win_rate_ties(self):
        y = pd.Series([1.0, 1.0])
        f = pd.Series([1.0, 5.0])
        b = pd.Series([1.0, 1.0])
        self.assertAlmostEqual(metrics.win_rate(y, f, b)["unweighted"], 0.25)


class EvaluateTests(unittest.TestCase):
    def test_development_partition_scores_every_model(self):
        rates, exposure = _synthetic_series()
        frame = evaluate.run_partition("development", rates, exposure, protocol.Protocol())
        self.assertFalse(frame.empty)
        self.assertEqual(set(frame["model"]), set(models.MAIN_ROUND))
        self.assertEqual(set(frame["universe"]), {"full", "common"})
        # failure/ineligibility counts partition the universe
        counts = frame["status_ok"] + frame["status_fallback"] + frame["status_ineligible"]
        self.assertTrue((counts == frame["n_series"]).all())
        base = frame[frame["model"] == models.BENCHMARK]
        self.assertTrue((base["relative_improvement"].abs() < 1e-9).all())


class GateTests(unittest.TestCase):
    def test_gate_passes_with_two_of_three_windows_and_classifies(self):
        proto = type("P", (), {"gate_min_improvement": 0.02})()
        rows = []
        for month in ("202509", "202510", "202511"):
            for model in (models.BENCHMARK, "naive", "autoets", "autoarima", models.SIMPLE_AVERAGE):
                improvement = 0.05 if (model == "autoets" and month != "202511") else -0.01
                rows.append(
                    {
                        "partition": "validation",
                        "universe": "full",
                        "model": model,
                        "target_month": month,
                        "relative_improvement": 0.0 if model == models.BENCHMARK else improvement,
                    }
                )
        frame = pd.DataFrame(rows)
        result = gate.gate_e1(frame, proto)
        self.assertEqual(result["verdict"], "PASS")
        self.assertIn("autoets", result["passing"])
        self.assertEqual(gate.classify_outcome(frame, result)["outcome"], "A")
        frame["relative_improvement"] = 0.0
        failed = gate.gate_e1(frame, proto)
        self.assertEqual(failed["verdict"], "FAIL")
        self.assertEqual(gate.classify_outcome(frame, failed)["outcome"], "B")


class CloseOutTests(unittest.TestCase):
    def test_final_month_is_reserved_from_dev_and_val_windows(self):
        proto = protocol.Protocol()
        windows = splits.build_windows(proto)
        used = set()
        for w in windows:
            if w.partition in ("development", "validation"):
                used |= set(w.target_months) | set(w.train_months)
        self.assertFalse(used & set(proto.final_months))

    def test_partition_hashes_are_distinct_and_deterministic(self):
        frame = pd.DataFrame(
            [
                {protocol.MONTH_COLUMN: month, "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", protocol.EXPOSURE_COLUMN: 100, protocol.CLAIM_COUNT_COLUMN: i}
                for i, month in enumerate((f"2025{m:02d}" for m in range(1, 13)))
            ]
        )
        proto = protocol.Protocol()
        hashes = report.partition_hashes(frame, proto)
        self.assertEqual(set(hashes), {"development", "validation", "final"})
        self.assertEqual(len(set(hashes.values())), 3)
        self.assertEqual(hashes, report.partition_hashes(frame, proto))


class GlobalModelsTests(unittest.TestCase):
    def _index(self):
        return pd.MultiIndex.from_product([["AC", "RO"], ["breast_imaging"], ["40-49"], ["Feminino"]])

    def test_seasonal_factor_lifts_when_a_prior_year_exists(self):
        long = global_models.series_long(global_models._panel_two_years())
        train = long[long[protocol.MONTH_COLUMN] <= "202510"]
        bench = global_models.forecast_benchmark(train, "202511", self._index())
        seasonal = global_models.forecast_seasonal_factor(train, "202511", self._index())
        self.assertTrue((seasonal >= bench - 1e-9).all())

    def test_one_year_falls_back_to_the_benchmark(self):
        long = global_models.series_long(global_models._panel_two_years())
        one_year = long[long[protocol.MONTH_COLUMN].str[:4] == "2025"]
        train = one_year[one_year[protocol.MONTH_COLUMN] <= "202508"]
        seasonal = global_models.forecast_seasonal_factor(train, "202511", self._index())
        bench = global_models.forecast_benchmark(train, "202511", self._index())
        self.assertTrue(np.allclose(seasonal.to_numpy(), bench.to_numpy()))

    def test_poisson_deviance(self):
        self.assertLess(global_models.poisson_deviance([10, 10], [10, 10]), 1e-9)
        self.assertGreater(global_models.poisson_deviance([10], [5]), 0)


class MultiYearTests(unittest.TestCase):
    def test_panel_months_and_year_correct_urls(self):
        months = multiyear.panel_months([2023, 2024])
        self.assertEqual(months[0], "202301")
        self.assertEqual(len(months), 24)
        self.assertTrue(
            multiyear.tiss_url("AC", "202401", "AMBULATORIAL", "AMB", "DET").endswith(
                "/TISS/AMBULATORIAL/2024/AC/AC_202401_AMB_DET.zip"
            )
        )
        self.assertTrue(
            multiyear.census_url("AC", "202401").endswith(
                "-024/202401/pda-024-icb-AC-2024_01.zip"
            )
        )
        self.assertEqual(len(multiyear.expected_sources("AC", "202401")), 5)

    def test_multiyear_v2_configuration(self):
        months, raw_rel, out_rel = multiyear_v2.configure([2023, 2024])
        self.assertEqual((months[0], months[-1], len(months)), ("202301", "202412", 24))
        self.assertEqual(raw_rel.as_posix(), "data/raw/ans/panel_2023_2024")
        self.assertEqual(out_rel.as_posix(), "data/interim/panel_2023_2024")


class MultiYearProtocolTests(unittest.TestCase):
    def test_multiyear_protocol_is_frozen_and_targets_the_seasonal_peak(self):
        proto = protocol.load_protocol("config/temporal_protocol_multiyear.json")
        self.assertTrue(proto.is_frozen())
        self.assertEqual(proto.val_months, ("202411", "202412"))
        self.assertEqual(proto.reference_months[0], "202301")


class RobustnessTests(unittest.TestCase):
    def _frame(self):
        return pd.DataFrame(
            {
                "series": ["AC|b|40-49|F", "RO|b|40-49|F"] * 2,
                "weight": [100.0, 50.0, 100.0, 50.0],
                "err_base": [10.0, 10.0, 10.0, 10.0],
                "err_cand": [5.0, 5.0, 20.0, 20.0],
                "service": ["breast_imaging"] * 4,
                "calendar": ["11", "11", "12", "12"],
                "window": ["202411", "202411", "202412", "202412"],
            }
        )

    def test_analyze_reports_the_cuts(self):
        result = robustness.analyze(self._frame())
        self.assertEqual(set(result["by_window"]), {"202411", "202412"})
        self.assertEqual(set(result["by_calendar"]), {"11", "12"})
        self.assertIn("gain_concentration_top5", result)

    def test_cluster_bootstrap_ci_is_ordered(self):
        boot = robustness.cluster_bootstrap(self._frame(), n_bootstrap=100, seed=1)
        self.assertLessEqual(boot["ci_low"], boot["ci_high"])


class SeasonalIndexTests(unittest.TestCase):
    def test_seasonal_index_is_contaminated_by_the_year_level_shift(self):
        # Two years, constant within-year level, different level; no within-year seasonality.
        rows = []
        for year, rate in ((2023, 10.0), (2024, 20.0)):
            for month in range(1, 13):
                exposure = 1000.0
                rows.append(
                    {
                        protocol.MONTH_COLUMN: f"{year}{month:02d}",
                        "SG_UF_BENEFICIARIO": "AC",
                        "category": "breast_imaging",
                        "age_bucket": "40-49",
                        "SEXO": "Feminino",
                        protocol.EXPOSURE_COLUMN: exposure,
                        protocol.CLAIM_COUNT_COLUMN: rate * exposure / 1000.0,
                    }
                )
        long = global_models.series_long(pd.DataFrame(rows))
        train = long[long[protocol.MONTH_COLUMN].astype(str).str.zfill(6) <= "202410"]
        index = global_models.seasonal_index(train)
        value = index.get(("breast_imaging", "11"))
        # no within-year seasonality, yet the pooled index for November is biased far from 1.0
        self.assertGreater(abs(value - 1.0), 0.1, value)


class DiagnosticsTests(unittest.TestCase):
    def test_quadrants_separate_intermittent_from_lumpy(self):
        from temporal.diagnostics import series_diagnostics

        # one all-zero series, one smooth (nonzero every month), one intermittent (alternating)
        rows = []
        for month in (f"2025{m:02d}" for m in range(1, 13)):
            for state, claim in (("AC", 0), ("RO", 5), ("PA", 0)):
                c = claim
                if state == "PA":
                    c = 5 if int(month[4:]) % 2 == 0 else 0
                rows.append(
                    {
                        protocol.MONTH_COLUMN: month,
                        "SG_UF_BENEFICIARIO": state,
                        "category": "breast_imaging",
                        "age_bucket": "40-49",
                        "SEXO": "Feminino",
                        protocol.EXPOSURE_COLUMN: 1000.0,
                        protocol.CLAIM_COUNT_COLUMN: c,
                    }
                )
        diag = series_diagnostics(pd.DataFrame(rows))
        self.assertAlmostEqual(diag["all_zero_share"], 1 / 3, places=3)
        self.assertGreater(diag["intermittent_share"], 0.0)
        self.assertIn("lumpy_share", diag)

    def test_intermittency_fields(self):
        rows = []
        for month in (f"2025{m:02d}" for m in range(1, 13)):
            rows.append({"reference_month": month, "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", protocol.EXPOSURE_COLUMN: 100.0, protocol.CLAIM_COUNT_COLUMN: 1})
        series = panel.build_series_panel(pd.DataFrame(rows))
        diag = diagnostics.series_diagnostics(series)
        self.assertEqual(diag["n_series"], 1)
        self.assertEqual(diag["n_months"], 12)
        self.assertEqual(diag["all_zero_share"], 0.0)


if __name__ == "__main__":
    unittest.main()
