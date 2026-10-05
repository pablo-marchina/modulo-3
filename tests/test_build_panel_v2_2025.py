"""Data-free tests for scripts/build_panel_v2_2025.py (#205).

Everything here is synthetic: no network and no reads from the real `data/` tree, so CI
runs the same command as a developer.
    python -m unittest discover -s tests -p test_build_panel_v2_2025.py
"""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_monthly_panel_2025 as panel  # noqa: E402
import build_panel_v2_2025 as build  # noqa: E402

MONTH = "202508"
ISO = "2025_08"


def _records_all_ok(month=MONTH):
    records = []
    for state in panel.STATES:
        for source in panel.expected_sources(state, month):
            records.append(
                {
                    "state": state,
                    "month": month,
                    "kind": source.kind,
                    "member_name": source.member_name,
                    "zip_rel": source.zip_rel,
                    "sha256": "0" * 64,
                    "size": 10,
                    "ok": True,
                    "reason": "",
                    "used": build.is_required(source.member_name),
                }
            )
    return records


def _write_zip(path: Path, member_name: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(member_name, "campo,valor\n1,2\n")


def _make_panel(panel_dir: Path, month=MONTH):
    """Create every expected archive for the month and a completeness report over them."""
    files = []
    for state in panel.STATES:
        for source in panel.expected_sources(state, month):
            zip_path = panel_dir / source.zip_rel
            _write_zip(zip_path, source.member_name)
            files.append(
                {
                    "state": state,
                    "month": month,
                    "kind": source.kind,
                    "member_name": source.member_name,
                    "zip_rel": source.zip_rel,
                    "size": zip_path.stat().st_size,
                    "sha256": "0" * 64,
                    "ok": True,
                    "reason": "",
                }
            )
    status_dir = panel_dir / panel.STATUS_DIRNAME
    status_dir.mkdir(parents=True, exist_ok=True)
    (status_dir / panel.COMPLETENESS_JSON).write_text(
        json.dumps({"panel": "2025", "files": files, "overall_complete": True}),
        encoding="utf-8",
    )


class SourceRecordTests(unittest.TestCase):
    def test_is_required_marks_only_the_recipe_inputs(self):
        self.assertTrue(build.is_required(f"AC_{MONTH}_AMB_DET.csv"))
        self.assertTrue(build.is_required(f"AC_{MONTH}_AMB_CONS.csv"))
        self.assertTrue(build.is_required(f"pda-024-icb-AC-{ISO}.csv"))
        self.assertFalse(build.is_required(f"AC_{MONTH}_HOSP_DET.csv"))
        self.assertFalse(build.is_required(f"AC_{MONTH}_HOSP_CONS.csv"))

    def test_assess_month_ok_when_required_sources_ok(self):
        status, reason = build.assess_month(MONTH, _records_all_ok())
        self.assertEqual(status, "ok")
        self.assertEqual(reason, "")

    def test_assess_month_blocks_on_a_missing_required_source(self):
        records = _records_all_ok()
        victim = next(r for r in records if r["member_name"].endswith("_AMB_CONS.csv"))
        victim["ok"] = False
        victim["reason"] = "truncated"
        status, reason = build.assess_month(MONTH, records)
        self.assertEqual(status, "BLOCK")
        self.assertIn("truncated", reason)
        self.assertIn(victim["state"], reason)

    def test_assess_month_ignores_a_broken_unused_source(self):
        records = _records_all_ok()
        for record in records:
            if record["member_name"].endswith("_HOSP_DET.csv"):
                record["ok"] = False
                record["reason"] = "truncated"
        status, _ = build.assess_month(MONTH, records)
        self.assertEqual(status, "ok")

    def test_month_source_records_folds_in_disk_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            panel_dir = Path(tmp)
            _make_panel(panel_dir)
            report, index = build.load_completeness(panel_dir)
            self.assertTrue(report["overall_complete"])
            records = build.month_source_records(MONTH, panel_dir, index)
            self.assertTrue(all(r["ok"] for r in records))
            # A required archive removed from disk must fall out of ok even if the report says ok.
            victim = next(r for r in records if r["used"])
            (panel_dir / victim["zip_rel"]).unlink()
            records = build.month_source_records(MONTH, panel_dir, index)
            victim = next(r for r in records if r["member_name"] == victim["member_name"])
            self.assertFalse(victim["ok"])


class CarrySplitTests(unittest.TestCase):
    def _frames(self):
        import pandas as pd

        monthly = pd.DataFrame(
            {
                "CD_MUNICIPIO_BENEFICIARIO": ["110001", "110002", "110003"],
                "SG_UF_BENEFICIARIO": ["RO", "RO", "RO"],
                "category": ["breast_imaging"] * 3,
                "age_bucket": ["40-49"] * 3,
                "SEXO": ["Feminino"] * 3,
                "QT_BENEFICIARIO_ATIVO": [100, 200, 300],
                "claim_count": [1, 2, 3],
                "rate_per_link": [0.01, 0.01, 0.01],
                "rate_per_1000": [10.0, 10.0, 10.0],
                "split": ["development", "development", "development"],
            }
        )
        manifest = pd.DataFrame(
            {
                "CD_MUNICIPIO_BENEFICIARIO": ["110001", "110002", "110003"],
                "split": ["sealed_holdout", "development", "development"],
            }
        )
        return monthly, manifest

    def test_carry_split_uses_the_manifest_labels(self):
        monthly, manifest = self._frames()
        out = build.carry_split(monthly, manifest)
        self.assertEqual(list(out.columns), build.TARGET_COLUMNS)
        self.assertEqual(out["split"].tolist(), ["sealed_holdout", "development", "development"])

    def test_carry_split_raises_when_a_municipality_is_absent(self):
        monthly, manifest = self._frames()
        with self.assertRaises(ValueError):
            build.carry_split(monthly, manifest.iloc[:2].copy())

    def test_carry_split_raises_on_duplicate_manifest_rows(self):
        import pandas as pd

        monthly, manifest = self._frames()
        duplicated = pd.concat([manifest, manifest.iloc[[0]]], ignore_index=True)
        with self.assertRaises(ValueError):
            build.carry_split(monthly, duplicated)


class SnapshotTests(unittest.TestCase):
    def _table(self):
        import pandas as pd

        return pd.DataFrame(
            {
                "CD_MUNICIPIO_BENEFICIARIO": ["110001", "110001", "110002"],
                "SG_UF_BENEFICIARIO": ["RO"] * 3,
                "category": ["breast_imaging"] * 3,
                "age_bucket": ["40-49"] * 3,
                "SEXO": ["Feminino"] * 3,
                "QT_BENEFICIARIO_ATIVO": [100, 100, 300],
                "claim_count": [0, 1, 2],
                "rate_per_link": [0.0, 0.01, 0.006],
                "rate_per_1000": [0.0, 10.0, 6.0],
                "split": ["development", "development", "sealed_holdout"],
            }
        )

    def test_month_snapshot_counts(self):
        snapshot = build.month_snapshot(self._table())
        self.assertEqual(snapshot["rows"], 3)
        self.assertEqual(snapshot["municipalities"], 2)
        self.assertEqual(snapshot["development_rows"], 2)
        self.assertEqual(snapshot["sealed_holdout_rows"], 1)
        self.assertEqual(snapshot["exposure"], 500)
        self.assertEqual(snapshot["events"], 3)
        self.assertAlmostEqual(snapshot["zero_row_share"], 1 / 3)

    def test_july_matches_locked_true_and_false(self):
        locked = self._table()
        equal, failures = build.july_matches_locked(locked.copy(), locked)
        self.assertTrue(equal)
        self.assertEqual(failures, [])
        tampered = locked.copy()
        tampered.loc[0, "QT_BENEFICIARIO_ATIVO"] = 999
        equal, failures = build.july_matches_locked(tampered, locked)
        self.assertFalse(equal)
        self.assertTrue(any("QT_BENEFICIARIO_ATIVO" in f for f in failures))

    def test_stack_months_adds_reference_month(self):
        import pandas as pd

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            self._table().to_csv(out_dir / "modeling_dataset_v2_202507.csv", index=False)
            self._table().to_csv(out_dir / "modeling_dataset_v2_202508.csv", index=False)
            stacked = build.stack_months(out_dir, ["202508", "202507"])
            self.assertEqual(list(stacked.columns)[0], "reference_month")
            self.assertEqual(len(stacked), 6)
            self.assertEqual(sorted(stacked["reference_month"].unique()), ["202507", "202508"])


class SandboxTests(unittest.TestCase):
    def test_prepare_sandbox_lays_out_the_expected_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            panel_dir = root / "panel"
            _make_panel(panel_dir)
            tuss = repo / "data" / "raw" / "ans" / "tuss" / "extracted"
            tuss.mkdir(parents=True)
            for name in build.TUSS_TABLES:
                (tuss / name).write_text("CD_TERMO,NM_TERMO\n1,x\n", encoding="utf-8")

            sandbox = root / "sandbox"
            build.prepare_sandbox(repo, panel_dir, MONTH, sandbox)

            for state in panel.STATES:
                self.assertTrue(
                    (sandbox / "tiss" / "ambulatorial" / "extracted" / state / f"{state}_{MONTH}_AMB_DET.csv").exists()
                )
                self.assertTrue(
                    (sandbox / "tiss" / "ambulatorial" / "extracted" / f"{state}_CONS" / f"{state}_{MONTH}_AMB_CONS.csv").exists()
                )
                self.assertTrue(
                    (sandbox / "beneficiarios" / "extracted" / f"pda-024-icb-{state}-{ISO}.csv").exists()
                )
            for name in build.TUSS_TABLES:
                self.assertTrue((sandbox / "tuss" / "extracted" / name).exists())


class ManifestTests(unittest.TestCase):
    def test_manifest_payload_shape(self):
        month_records = {
            "202501": {"status": "built", "rows": 10},
            "202502": {"status": "BLOCK", "reason": "missing"},
        }
        payload = build.build_manifest_payload(
            {"overall_complete": False},
            month_records,
            months=["202501", "202502"],
            july_equal=True,
            july_full_frame_equal=True,
            locked_hash="abc",
        )
        self.assertEqual(payload["issue"], "#205")
        self.assertEqual(payload["generator"]["commit"], build.rebuild.COMMIT)
        self.assertEqual(payload["reference_months"], ["202501", "202502"])
        self.assertEqual(payload["totals"], {"months": 2, "months_built": 1, "months_blocked": 1})
        self.assertTrue(payload["july_equals_locked"])
        self.assertTrue(payload["july_full_frame_equal"])
        self.assertEqual(payload["locked_july_sha256"], "abc")
        self.assertFalse(payload["storage_policy"]["commit_rows"])


if __name__ == "__main__":
    unittest.main()
