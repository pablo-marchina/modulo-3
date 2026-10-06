"""Data-free tests for the identifier and network gates (#207).

Everything here is synthetic: no network and no reads from the PARTNER_CONFIDENTIAL tree, so CI
runs the same command a developer runs.
    python -m unittest discover -s tests -p test_network_gates.py
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "audit"))
import extract_network  # noqa: E402
import identifier_compatibility as ic  # noqa: E402
import network_common as nc  # noqa: E402
import network_semantics as ns  # noqa: E402


class CommonTests(unittest.TestCase):
    def test_committed_thresholds_load(self):
        thresholds = nc.load_thresholds(Path(__file__).resolve().parents[1])
        self.assertIn("identifier_compatibility", thresholds)
        self.assertIn("network_semantics", thresholds)

    def test_threshold_verdict_boundaries(self):
        self.assertEqual(nc.threshold_verdict(0.95, 0.9, 0.7), "PASS")
        self.assertEqual(nc.threshold_verdict(0.8, 0.9, 0.7), "WARN")
        self.assertEqual(nc.threshold_verdict(0.5, 0.9, 0.7), "BLOCK")

    def test_worst_verdict(self):
        self.assertEqual(nc.worst_verdict("PASS", "WARN", "PASS"), "WARN")
        self.assertEqual(nc.worst_verdict("PASS", "BLOCK", "WARN"), "BLOCK")

    def test_provider_name_guard(self):
        with self.assertRaises(ValueError):
            nc.assert_no_provider_names("report with HOSP A inside", ["HOSP A"])
        nc.assert_no_provider_names("counts only", ["HOSP A"])


class ExtractNetworkTests(unittest.TestCase):
    def test_normalise_filters_north_and_keeps_duplicates(self):
        import pandas as pd
        raw = pd.DataFrame(
            [
                {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "1", "CD_PLANO": "111",
                 "CD_CNES": "9", "NM_ESTABELECIMENTO_SAUDE": "HOSP A", "CD_MUNICIPIO": "110001",
                 "NM_REGIAO": "Norte", "MARKET_SHARE_PCT": "25.0", "MARKET_SHARE_PCT_INT": "250"},
                {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "1", "CD_PLANO": "111",
                 "CD_CNES": "9", "NM_ESTABELECIMENTO_SAUDE": "HOSP A", "CD_MUNICIPIO": "110001",
                 "NM_REGIAO": "Norte", "MARKET_SHARE_PCT": "25.0", "MARKET_SHARE_PCT_INT": "250"},
                {"SG_UF": "SP", "CD_OPERADORA": "0002", "ID_PLANO": "2", "CD_PLANO": "222",
                 "CD_CNES": "8", "NM_ESTABELECIMENTO_SAUDE": "HOSP B", "CD_MUNICIPIO": "350000",
                 "NM_REGIAO": "Sudeste", "MARKET_SHARE_PCT": "10.0", "MARKET_SHARE_PCT_INT": "100"},
            ]
        )
        out = extract_network.normalise_chunk(raw, extract_network.HOSPITALAR_OUT)
        self.assertEqual(list(out.columns), extract_network.HOSPITALAR_OUT)
        self.assertEqual(len(out), 2)  # SP dropped; the duplicate is kept (no averaging)
        self.assertEqual(out["MARKET_SHARE_PCT_RAW"].tolist(), [25.0, 25.0])

    def test_selfcheck(self):
        extract_network._selfcheck()


class IdentifierCompatibilityTests(unittest.TestCase):
    def _frames(self):
        import pandas as pd
        census = pd.DataFrame(
            [
                {"CD_OPERADORA": "0001", "CD_PLANO": "111", "exposure": 100.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "222", "exposure": 50.0},
                {"CD_OPERADORA": "0002", "CD_PLANO": "333", "exposure": 40.0},
            ]
        )
        network = pd.DataFrame(
            [
                {"CD_OPERADORA": "0001", "CD_PLANO": "111"},
                {"CD_OPERADORA": "0001", "CD_PLANO": "222"},
            ]
        )
        return census, network

    def test_metrics(self):
        census, network = self._frames()
        metrics = ic.compatibility_metrics(census, network)
        self.assertEqual(metrics["census_plans"], 3)
        self.assertEqual(metrics["network_plans"], 2)
        self.assertEqual(metrics["matched_plans"], 2)
        self.assertAlmostEqual(metrics["row_match_rate"], 2 / 3)
        self.assertAlmostEqual(metrics["exposure_weighted_match_rate"], 150 / 190)

    def test_evaluate(self):
        census, network = self._frames()
        metrics = ic.compatibility_metrics(census, network)
        thresholds = {
            "identifier_compatibility": {
                "pass_min_exposure_weighted_match": 0.8,
                "warn_min_exposure_weighted_match": 0.6,
            }
        }
        verdict, reason = ic.evaluate(metrics, thresholds)
        self.assertEqual(verdict, "WARN")
        self.assertNotIn("hosp", reason.lower())

    def test_selfcheck(self):
        ic._selfcheck()


class NetworkSemanticsTests(unittest.TestCase):
    def _frame(self):
        import pandas as pd
        return pd.DataFrame(
            [
                {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 60.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 40.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 50.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 20.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 80.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 50.0},
                {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 25.0},
            ]
        )

    def test_semantics_detects_conflicts(self):
        metrics = ns.plan_semantics(self._frame(), share_sum_tolerance=0.01)
        self.assertEqual(metrics["plans"], 3)
        self.assertEqual(metrics["cells"], 3)
        self.assertEqual(metrics["over_allocated_cells"], 1)
        self.assertEqual(metrics["duplicate_conflict_keys"], 1)

    def test_evaluate_blocks(self):
        metrics = ns.plan_semantics(self._frame(), share_sum_tolerance=0.01)
        thresholds = {
            "network_semantics": {
                "share_sum_tolerance": 0.01,
                "pass_min_declared_share_cell_share": 0.5,
                "warn_min_declared_share_cell_share": 0.05,
                "pass_max_conflict_cell_share": 0.0,
                "warn_max_conflict_cell_share": 0.05,
                "pass_max_duplicate_conflict_share": 0.0,
                "warn_max_duplicate_conflict_share": 0.05,
            }
        }
        verdict, _ = ns.evaluate(metrics, thresholds)
        self.assertEqual(verdict, "BLOCK")

    def test_selfcheck(self):
        ns._selfcheck()


if __name__ == "__main__":
    unittest.main()
