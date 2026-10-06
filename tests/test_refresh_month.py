"""Data-free tests for scripts/refresh_month.py (#209).

Everything here is synthetic: no network and no reads from the real `data/` tree, so CI runs the
same command as a developer. The one committed input read is the operational rate table, which is
part of the repository.
    python -m unittest discover -s tests -p test_refresh_month.py
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src" / "final_model"))
import build_monthly_panel_2025 as panel  # noqa: E402
import config  # noqa: E402
import final_decision as fd  # noqa: E402
import refresh_month as rm  # noqa: E402
import scoring  # noqa: E402
from test_out_of_time import synthetic_frame  # noqa: E402


def _record(
    state: str, month: str, ok: bool = True, member: str = "AC_AMB_DET.csv"
) -> dict:
    return {
        "state": state,
        "month": month,
        "kind": "tiss",
        "member_name": member,
        "zip_rel": f"{state}/{member}",
        "url": "https://example.invalid/x.zip",
        "size": 10,
        "sha256": "0" * 64,
        "ok": ok,
        "reason": "" if ok else "truncated",
    }


def _full_records() -> list[dict]:
    return [
        _record(state, month)
        for state in panel.STATES
        for month in panel.MONTHS
        for _ in range(5)
    ]


def _month_frame():
    return synthetic_frame(0, municipalities=8, sealed=2)


class SummarizeRecordsTests(unittest.TestCase):
    def test_a_complete_report_is_overall_complete(self):
        summary = rm.summarize_records(_full_records())
        self.assertTrue(summary["overall_complete"])
        self.assertEqual(summary["totals"]["files"], 420)
        self.assertEqual(summary["totals"]["months_blocked"], 0)
        for state in panel.STATES:
            for month in panel.MONTHS:
                self.assertEqual(summary["cells"][state][month], "ok")

    def test_a_blocked_file_blocks_its_cell_and_the_overall_report(self):
        records = _full_records()
        records[0]["ok"] = False
        summary = rm.summarize_records(records)
        self.assertFalse(summary["overall_complete"])
        self.assertEqual(summary["totals"]["files_blocked"], 1)
        self.assertEqual(summary["cells"][panel.STATES[0]][panel.MONTHS[0]], "BLOCK")

    def test_a_partial_report_is_not_overall_complete(self):
        summary = rm.summarize_records([_record("AC", "202501")])
        self.assertFalse(summary["overall_complete"])
        self.assertEqual(summary["cells"]["AC"]["202501"], "ok")
        self.assertEqual(summary["cells"]["AC"]["202502"], "BLOCK")


class UpsertReportTests(unittest.TestCase):
    def test_upsert_replaces_only_the_target_month_and_keeps_the_rest_verbatim(self):
        report = {
            "files": [
                _record("AC", "202501", member="a.csv"),
                _record("AM", "202501", member="b.csv"),
                _record("AC", "202502", member="old.csv"),
            ]
        }
        fresh = [_record("AC", "202502", member="new.csv"), _record("AM", "202502")]
        merged = rm.upsert_month_records(report, "202502", fresh)
        kept = [r for r in merged["files"] if r["month"] != "202502"]
        self.assertEqual(kept, report["files"][:2])
        self.assertEqual(
            [r["member_name"] for r in merged["files"] if r["month"] == "202502"],
            ["new.csv", "AC_AMB_DET.csv"],
        )

    def test_upsert_report_file_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            panel_dir = Path(tmp)
            records = [_record(state, "202501") for state in panel.STATES]
            summary = rm.upsert_report_file(panel_dir, "202501", records)
            json_path = panel_dir / panel.STATUS_DIRNAME / panel.COMPLETENESS_JSON
            md_path = panel_dir / panel.STATUS_DIRNAME / panel.COMPLETENESS_MD
            self.assertTrue(json_path.exists())
            self.assertTrue(md_path.exists())
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), summary)

    def test_upsert_reads_an_existing_report_and_adds_a_second_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            panel_dir = Path(tmp)
            rm.upsert_report_file(panel_dir, "202501", [_record("AC", "202501")])
            summary = rm.upsert_report_file(
                panel_dir, "202502", [_record("AC", "202502")]
            )
            self.assertEqual(summary["cells"]["AC"]["202501"], "ok")
            self.assertEqual(summary["cells"]["AC"]["202502"], "ok")
            self.assertEqual(len(summary["files"]), 2)


class DownloadTests(unittest.TestCase):
    def test_no_download_records_every_archive_missing_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = rm.download_month(
                Path(tmp), "202501", download=False, force=False
            )
            self.assertEqual(len(records), len(panel.STATES) * 5)
            self.assertTrue(all(not r["ok"] for r in records))
            self.assertTrue(all(r["reason"] == "missing" for r in records))


class ScoringContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monthly = _month_frame()
        cls.table = scoring.fit_rate_table(
            cls.monthly, model_version="test", operational=True
        )
        cls.scored = scoring.predict(cls.monthly, cls.table, fd.OPERATIONAL_ORIGIN)

    def test_a_month_scored_by_the_operational_table_passes_the_contract(self):
        checks = rm.check_month_scoring(self.monthly, self.table, self.scored)
        self.assertEqual(checks["rows"], len(self.monthly))
        self.assertEqual(checks["strata"], len(self.table.rates))
        self.assertEqual(set(self.scored["prediction_origin"]), {fd.OPERATIONAL_ORIGIN})
        self.assertEqual(set(self.scored["evidence_type"]), {"MODEL_PREDICTED"})

    def test_a_broken_expected_events_identity_is_refused(self):
        broken = self.scored.copy()
        broken.loc[broken.index[0], "predicted_expected_events"] += 1.0
        with self.assertRaises(rm.ScoringContractError):
            rm.check_month_scoring(self.monthly, self.table, broken)

    def test_a_wrong_origin_is_refused(self):
        broken = self.scored.copy()
        broken["prediction_origin"] = "OUT_OF_TIME"
        with self.assertRaises(rm.ScoringContractError):
            rm.check_month_scoring(self.monthly, self.table, broken)

    def test_a_misaligned_scored_frame_is_refused(self):
        with self.assertRaises(rm.ScoringContractError):
            rm.check_month_scoring(self.monthly, self.table, self.scored.iloc[:-1])


class ExportTests(unittest.TestCase):
    def test_export_drops_split_adds_reference_month_and_keeps_every_row(self):
        monthly = _month_frame()
        export = rm.build_export_frame(monthly, "202512")
        self.assertEqual(list(export.columns), rm.EXPORT_COLUMNS)
        self.assertNotIn(config.SPLIT_COLUMN, export.columns)
        self.assertEqual(len(export), len(monthly))
        self.assertEqual(
            export[config.GROUP_COLUMN].nunique(),
            monthly[config.GROUP_COLUMN].nunique(),
        )
        self.assertEqual(set(export["reference_month"].astype(str)), {"202512"})

    def test_a_valid_export_passes_validation(self):
        export = rm.build_export_frame(_month_frame(), "202512")
        rm.validate_export_frame(export, "202512")

    def test_an_extra_or_missing_column_is_refused(self):
        export = rm.build_export_frame(_month_frame(), "202512")
        with self.assertRaises(rm.ScoringContractError):
            rm.validate_export_frame(export.drop(columns=["rate_per_link"]), "202512")
        with self.assertRaises(rm.ScoringContractError):
            rm.validate_export_frame(export.assign(extra=1), "202512")

    def test_the_wrong_reference_month_is_refused(self):
        export = rm.build_export_frame(_month_frame(), "202512")
        export["reference_month"] = "202511"
        with self.assertRaises(rm.ScoringContractError):
            rm.validate_export_frame(export, "202512")

    def test_a_broken_rate_identity_is_refused(self):
        export = rm.build_export_frame(_month_frame(), "202512")
        export.loc[export.index[0], "rate_per_1000"] += 5.0
        with self.assertRaises(rm.ScoringContractError):
            rm.validate_export_frame(export, "202512")

    def test_duplicate_keys_are_refused(self):
        export = rm.build_export_frame(_month_frame(), "202512")
        duplicated = pd.concat([export, export.iloc[[0]]], ignore_index=True)
        with self.assertRaises(rm.ScoringContractError):
            rm.validate_export_frame(duplicated, "202512")


class ManifestMergeTests(unittest.TestCase):
    def _manifest(self):
        return {
            "artifact": "panel_2025 V2 modeling tables",
            "issue": "#205",
            "reference_months": ["202501"],
            "months": {
                "202501": {
                    "status": "built",
                    "reason": "",
                    "source_files": [],
                    "rows": 1,
                    "municipalities": 1,
                    "development_rows": 1,
                    "sealed_holdout_rows": 0,
                    "exposure": 10,
                    "events": 1,
                    "zero_row_share": 0.0,
                }
            },
            "totals": {"months": 1, "months_built": 1, "months_blocked": 0},
            "part1_overall_complete": False,
            "custom_field": "keep-me",
        }

    def test_merge_replaces_only_the_target_month_and_recomputes_totals(self):
        manifest = self._manifest()
        monthly = _month_frame()
        records = [{"state": "AC", "month": "202508", "used": True}]
        payload = rm.merge_manifest_month(manifest, "202508", monthly, records, True)
        self.assertEqual(payload["months"]["202501"], manifest["months"]["202501"])
        entry = payload["months"]["202508"]
        self.assertEqual(entry["status"], "built")
        self.assertEqual(entry["reason"], "")
        self.assertEqual(entry["source_files"], records)
        self.assertEqual(entry["rows"], len(monthly))
        self.assertEqual(
            entry["municipalities"], monthly[config.GROUP_COLUMN].nunique()
        )
        self.assertEqual(payload["reference_months"], ["202501", "202508"])
        self.assertEqual(
            payload["totals"], {"months": 2, "months_built": 2, "months_blocked": 0}
        )
        self.assertTrue(payload["part1_overall_complete"])
        self.assertEqual(payload["custom_field"], "keep-me")

    def test_merge_does_not_mutate_the_input_manifest(self):
        manifest = self._manifest()
        before = json.loads(json.dumps(manifest))
        rm.merge_manifest_month(manifest, "202508", _month_frame(), [], True)
        self.assertEqual(manifest, before)


class OperationalTableLoadTests(unittest.TestCase):
    def test_the_committed_operational_table_loads(self):
        table = fd.load_operational_table(ROOT)
        self.assertTrue(table.operational)
        self.assertEqual(table.model_version, fd.OPERATIONAL_VERSION)
        self.assertGreater(len(table.rates), 0)
        self.assertEqual(list(table.support.columns), ["n_rows", "exposure"])


class OperationalTableDriftTests(unittest.TestCase):
    def _write_table(self, repo, mutate):
        payload = json.loads((ROOT / fd.OPERATIONAL_TABLE).read_text(encoding="utf-8"))
        mutate(payload)
        target = repo / fd.OPERATIONAL_TABLE
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload), encoding="utf-8")

    def test_a_wrong_model_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write_table(repo, lambda payload: payload.update(model_version="1999"))
            with self.assertRaises(ValueError):
                fd.load_operational_table(repo)

    def test_a_wrong_declared_field_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write_table(repo, lambda payload: payload.update(artifact="wrong"))
            with self.assertRaises(ValueError):
                fd.load_operational_table(repo)


class OriginNoticeTests(unittest.TestCase):
    def test_the_notice_fires_for_a_test_window_month(self):
        notice = rm.upload_origin_notice("202512")
        self.assertIsNotNone(notice)
        self.assertIn("OPERATIONAL", notice)

    def test_the_notice_is_absent_for_a_development_month(self):
        self.assertIsNone(rm.upload_origin_notice("202506"))


class AtomicExportTests(unittest.TestCase):
    def _tmp_repo(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        (repo / ".git").mkdir()
        return repo

    def _stale_export(self, repo, month):
        export = repo / rm.EXPORT_DIR / rm.EXPORT_NAME.format(month=month)
        export.parent.mkdir(parents=True, exist_ok=True)
        export.write_text("stale\n", encoding="utf-8")
        return export

    def test_a_blocked_run_removes_a_stale_export(self):
        repo = self._tmp_repo()
        export = self._stale_export(repo, "202512")
        with self.assertRaises(rm.BlockedMonth):
            rm.run_month(repo, "202512", dest=str(repo / "panel"), no_download=True)
        self.assertFalse(export.exists())

    def test_main_returns_two_removes_the_export_and_prints_the_origin_notice(self):
        repo = self._tmp_repo()
        export = self._stale_export(repo, "202512")
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = rm.main(
                [
                    "--month",
                    "202512",
                    "--repo",
                    str(repo),
                    "--dest",
                    str(repo / "panel"),
                    "--no-download",
                ]
            )
        self.assertEqual(code, 2)
        self.assertFalse(export.exists())
        self.assertIn("OPERATIONAL", stdout.getvalue())


class LockedJulyTests(unittest.TestCase):
    def test_run_month_refuses_the_locked_july_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".git").mkdir()
            export = repo / rm.EXPORT_DIR / rm.EXPORT_NAME.format(month="202507")
            export.parent.mkdir(parents=True, exist_ok=True)
            export.write_text("stale\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                rm.run_month(repo, "202507", dest=str(repo / "panel"), no_download=True)
            self.assertFalse(export.exists())


if __name__ == "__main__":
    unittest.main()
