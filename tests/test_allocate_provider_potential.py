"""Data-free tests for the provider allocation scenario (#208).

Everything here is synthetic: no network and no reads from the PARTNER_CONFIDENTIAL tree, so CI
runs the same command a developer runs.
    python -m unittest discover -s tests -p test_allocate_provider_potential.py
"""

import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "business"))
import allocate_provider_potential as ap  # noqa: E402


def _network_frame():
    return pd.DataFrame(
        [
            # plan 111 declares the whole universe
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "1", ap.SHARE_RAW_COLUMN: 60.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "2", ap.SHARE_RAW_COLUMN: 40.0},
            # plan 222 under-declared (0.7) and repeats provider 2 with a different share
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "1", ap.SHARE_RAW_COLUMN: 50.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", ap.SHARE_RAW_COLUMN: 20.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", ap.SHARE_RAW_COLUMN: 99.0},
            # plan 333 over-declared (1.3) -> over_declared_share 0.3, shares rescaled
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "1", ap.SHARE_RAW_COLUMN: 80.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "2", ap.SHARE_RAW_COLUMN: 50.0},
            # plan 444 declares nothing
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "CD_CNES": "1", ap.SHARE_RAW_COLUMN: 0.0},
        ]
    )


def _potential_frame():
    """The aggregated plan-city potential `load_plan_city_potential` returns."""
    return pd.DataFrame(
        [
            {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 100.0, "plan_city_exposure": 1000.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 50.0, "plan_city_exposure": 500.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 70.0, "plan_city_exposure": 700.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 30.0, "plan_city_exposure": 300.0},
        ]
    )


def _plan_city_csv_frame():
    """The raw #206 CSV shape, summing (over age/sex) to `_potential_frame`."""
    rows = [
        ("111", 600.0, 60.0),
        ("111", 400.0, 40.0),
        ("222", 300.0, 30.0),
        ("222", 200.0, 20.0),
        ("333", 700.0, 70.0),
        ("444", 300.0, 30.0),
    ]
    return pd.DataFrame(
        [
            {
                "SG_UF": "AC",
                "CD_OPERADORA": "0001",
                "CD_PLANO": plan,
                "CD_MUNICIPIO": "110001",
                "category": "breast_imaging",
                ap.EXPOSURE_COLUMN: exposure,
                ap.POTENTIAL_COLUMN: potential,
            }
            for plan, exposure, potential in rows
        ]
    )


def _load_providers(frame):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "network.csv"
        frame.to_csv(path, index=False)
        return ap.load_network_shares(path)


class GateTests(unittest.TestCase):
    def test_gate_allows_only_pass_and_warn(self):
        self.assertTrue(ap.gate_allows("PASS"))
        self.assertTrue(ap.gate_allows("WARN"))
        self.assertFalse(ap.gate_allows("BLOCK"))

    def test_blocked_report_states_reason(self):
        gate = {"verdict": "BLOCK", "gates": {"network_semantics": {"verdict": "BLOCK", "reason": "2.4% declared"}}}
        text = ap.render_blocked(gate)
        self.assertIn("BLOCK", text)
        self.assertIn("2.4% declared", text)
        self.assertIn("plans by city", text)

    def test_render_blocked_uses_the_gate_reference_month(self):
        text = ap.render_blocked({"verdict": "BLOCK", "reference_month": "209901", "gates": {}})
        self.assertIn("209901", text)

    def test_render_blocked_tolerates_a_malformed_payload(self):
        # a per-gate entry missing verdict/reason must not raise; it falls back.
        text = ap.render_blocked({"gates": {"network_semantics": {"reason": "only reason"}}})
        self.assertIn("BLOCK", text)
        self.assertIn("only reason", text)


class NetworkShareTests(unittest.TestCase):
    def test_shares_normalize_and_flag_out_of_scope(self):
        providers, cells = _load_providers(_network_frame())
        self.assertEqual(set(providers["CD_PLANO"]), {"111", "222", "333"})
        # provider 2 repeats in plan 222; the first share is kept, so 0.5 + 0.2 = 0.7.
        sums = providers.groupby(ap.PLAN_CELL_KEYS)["share_within_plan"].sum()
        self.assertTrue(all(abs(value - 1.0) < 1e-9 for value in sums))
        cell222 = cells.loc[cells["CD_PLANO"] == "222"].iloc[0]
        self.assertAlmostEqual(float(cell222["out_of_scope_share"]), 0.3)
        cell111 = cells.loc[cells["CD_PLANO"] == "111"].iloc[0]
        self.assertAlmostEqual(float(cell111["out_of_scope_share"]), 0.0)

    def test_over_declared_cell_is_flagged_and_rescaled(self):
        providers, cells = _load_providers(_network_frame())
        cell333 = cells.loc[cells["CD_PLANO"] == "333"].iloc[0]
        self.assertAlmostEqual(float(cell333["over_declared_share"]), 0.3)
        self.assertAlmostEqual(float(cell333["out_of_scope_share"]), 0.0)
        rescale = providers.loc[providers["CD_PLANO"] == "333", "share_within_plan"].sum()
        self.assertAlmostEqual(float(rescale), 1.0)

    def test_leading_zero_keys_still_join(self):
        # plan-city key "111" must meet a zero-padded network key "000111".
        frame = _network_frame().copy()
        frame["CD_PLANO"] = "000" + frame["CD_PLANO"].astype(str)
        providers, _ = _load_providers(frame)
        self.assertIn("111", set(providers["CD_PLANO"]))

    def test_non_finite_share_is_refused(self):
        frame = _network_frame().copy()
        frame.loc[0, ap.SHARE_RAW_COLUMN] = math.nan
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "network.csv"
            frame.to_csv(path, index=False)
            with self.assertRaises(ValueError):
                ap.load_network_shares(path)

    def test_name_column_is_excluded_end_to_end(self):
        frame = _network_frame().copy()
        frame[ap.PROVIDER_NAME_COLUMN] = "HOSPITAL FICTICIO"
        providers, _ = _load_providers(frame)
        self.assertNotIn(ap.PROVIDER_NAME_COLUMN, providers.columns)
        allocated = ap.allocate(_potential_frame(), providers, "PASS")
        self.assertNotIn(ap.PROVIDER_NAME_COLUMN, allocated.columns)
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "scenario.csv"
            ap.write_scenario(allocated, out_path)
            text = out_path.read_text(encoding="utf-8")
        self.assertNotIn("HOSPITAL FICTICIO", text)

    def test_name_column_is_refused(self):
        with self.assertRaises(ValueError):
            ap.assert_no_name_column(pd.DataFrame({ap.PROVIDER_NAME_COLUMN: ["X"]}))


class AllocationTests(unittest.TestCase):
    def _allocated(self):
        providers, _ = _load_providers(_network_frame())
        return ap.allocate(_potential_frame(), providers, "WARN")

    def test_provider_rows_sum_to_the_profile_potential(self):
        allocated = self._allocated()
        by_profile = allocated.groupby(ap.PROFILE_KEYS)["provider_potential_events"].sum()
        targets = (
            ap._normalise_profile_keys(_potential_frame())
            .set_index(ap.PROFILE_KEYS)["plan_city_potential_events"]
        )
        for key, total in by_profile.items():
            self.assertAlmostEqual(float(total), float(targets.loc[key]))
        conservation = ap.enforce_conservation(allocated)
        self.assertTrue(conservation["within_tolerance"].all())

    def test_every_flag_is_set(self):
        allocated = self._allocated()
        self.assertTrue(allocated["evidence_type"].eq(ap.EVIDENCE_TYPE).all())
        self.assertTrue(allocated["approximate_static_snapshot"].eq(True).all())
        self.assertTrue(allocated["service_capability_verified"].eq(False).all())
        self.assertTrue(allocated["gate_status"].eq("WARN").all())

    def test_undeclared_cell_has_no_rows(self):
        allocated = self._allocated()
        self.assertNotIn("444", set(allocated["CD_PLANO"]))
        recon = ap.reconcile_out_of_scope(_potential_frame(), allocated)
        self.assertTrue(recon["reconciles"])
        self.assertAlmostEqual(recon["undeclared_cell_potential"], 30.0)
        # the caveat mass is the rescaled remainder on the under-declared cell: 50 x 0.3 = 15.
        self.assertAlmostEqual(recon["caveated_out_of_scope_potential"], 15.0)

    def test_empty_allocation_reconciles(self):
        providers, _ = _load_providers(_network_frame())
        empty = ap.allocate(_potential_frame(), providers.iloc[0:0], "PASS")
        recon = ap.reconcile_out_of_scope(_potential_frame(), empty)
        self.assertEqual(recon["allocated_potential"], 0.0)
        self.assertEqual(recon["caveated_out_of_scope_potential"], 0.0)
        self.assertAlmostEqual(recon["undeclared_cell_potential"], recon["total_potential"])
        self.assertTrue(recon["reconciles"])

    def test_conservation_tripwire(self):
        allocated = self._allocated()
        allocated.loc[allocated.index[0], "provider_potential_events"] += 1.0
        with self.assertRaises(ValueError):
            ap.enforce_conservation(allocated)

    def test_provider_name_guard(self):
        with self.assertRaises(ValueError):
            ap.assert_no_provider_names("row with HOSP A inside", ["HOSP A"])


class MainTests(unittest.TestCase):
    def test_block_gate_writes_reason_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            gate = tmp / "gate.json"
            gate.write_text(
                json.dumps({"verdict": "BLOCK", "gates": {"network_semantics": {"verdict": "BLOCK", "reason": "sparse"}}}),
                encoding="utf-8",
            )
            out = tmp / "scenario.csv"
            blocked = tmp / "blocked.md"
            code = ap.main(["--gate", str(gate), "--out", str(out), "--blocked-out", str(blocked)])
            self.assertEqual(code, 0)
            self.assertTrue(blocked.exists())
            self.assertIn("sparse", blocked.read_text(encoding="utf-8"))
            self.assertFalse(out.exists())

    def test_pass_gate_writes_the_scenario(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            gate = tmp / "gate.json"
            gate.write_text(json.dumps({"verdict": "PASS", "gates": {}}), encoding="utf-8")
            network = tmp / "network.csv"
            _network_frame().to_csv(network, index=False)
            plan_city = tmp / "plan_city.csv"
            _plan_city_csv_frame().to_csv(plan_city, index=False)
            out = tmp / "scenario.csv"
            blocked = tmp / "blocked.md"
            code = ap.main(
                [
                    "--gate", str(gate),
                    "--network", str(network),
                    "--plan-city", str(plan_city),
                    "--out", str(out),
                    "--blocked-out", str(blocked),
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue(out.exists())
            self.assertFalse(blocked.exists())
            written = pd.read_csv(out)
            self.assertEqual(list(written.columns), ap.OUTPUT_COLUMNS)
            self.assertTrue(written["gate_status"].eq("PASS").all())


if __name__ == "__main__":
    unittest.main()
