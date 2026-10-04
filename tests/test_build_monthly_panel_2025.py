"""Data-free tests for scripts/build_monthly_panel_2025.py (#204).

Everything here is synthetic: no network and no reads from `data/`, so CI runs
the same command as a developer.
    python -m unittest discover -s tests -p test_build_monthly_panel_2025.py
"""

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_monthly_panel_2025 as panel  # noqa: E402


def _member_bytes() -> bytes:
    """An incompressible-ish payload larger than the plausibility floor."""
    return (b"campo,valor\n" + b"x" * panel.MIN_PLAUSIBLE_BYTES) * 2


def _write_zip(path: Path, member_name: str, payload: bytes | None = None) -> None:
    # ZIP_STORED keeps the archive above MIN_PLAUSIBLE_BYTES without compression.
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(
            member_name, payload if payload is not None else _member_bytes()
        )


class ExpectedSourcesTests(unittest.TestCase):
    def test_cell_has_four_tiss_plus_census(self):
        sources = panel.expected_sources("AC", "202501")
        self.assertEqual(len(sources), 5)
        self.assertEqual([source.kind for source in sources], ["tiss"] * 4 + ["census"])

    def test_tiss_names_and_urls_are_exact(self):
        by_member = {
            source.member_name: source
            for source in panel.expected_sources("AC", "202501")
        }
        amb_cons = by_member["AC_202501_AMB_CONS.csv"]
        self.assertEqual(
            amb_cons.url,
            "https://dadosabertos.ans.gov.br/FTP/PDA/TISS/AMBULATORIAL/2025/AC/"
            "AC_202501_AMB_CONS.zip",
        )
        self.assertEqual(
            amb_cons.zip_rel, "raw/tiss/ambulatorial/AC/AC_202501_AMB_CONS.zip"
        )

        hosp_det = by_member["AC_202501_HOSP_DET.csv"]
        self.assertEqual(
            hosp_det.url,
            "https://dadosabertos.ans.gov.br/FTP/PDA/TISS/HOSPITALAR/2025/AC/"
            "AC_202501_HOSP_DET.zip",
        )
        self.assertEqual(
            hosp_det.zip_rel, "raw/tiss/hospitalar/AC/AC_202501_HOSP_DET.zip"
        )

    def test_census_iso_month_mapping(self):
        for month, iso in [
            ("202501", "2025_01"),
            ("202510", "2025_10"),
            ("202512", "2025_12"),
        ]:
            stamp = f"pda-024-icb-AM-{iso}"
            census = panel.expected_sources("AM", month)[-1]
            self.assertEqual(census.member_name, f"{stamp}.csv")
            self.assertEqual(census.zip_rel, f"raw/beneficiarios/{month}/{stamp}.zip")
            self.assertEqual(
                census.url,
                "https://dadosabertos.ans.gov.br/FTP/PDA/"
                f"informacoes_consolidadas_de_beneficiarios-024/{month}/{stamp}.zip",
            )

    def test_full_panel_has_420_sources(self):
        total = sum(
            len(panel.expected_sources(state, month))
            for state in panel.STATES
            for month in panel.MONTHS
        )
        self.assertEqual(len(panel.STATES), 7)
        self.assertEqual(len(panel.MONTHS), 12)
        self.assertEqual(total, 420)


class BlockingTests(unittest.TestCase):
    @staticmethod
    def _result(ok: bool) -> types.SimpleNamespace:
        return types.SimpleNamespace(ok=ok)

    def test_all_ok_is_not_blocked(self):
        self.assertFalse(panel.month_blocked([self._result(True) for _ in range(5)]))

    def test_one_failure_blocks_the_month(self):
        results = [self._result(True) for _ in range(4)] + [self._result(False)]
        self.assertTrue(panel.month_blocked(results))


class ValidateZipTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_missing_file(self):
        ok, reason = panel.validate_zip(self.root / "absent.zip", "m.csv")
        self.assertFalse(ok)
        self.assertEqual(reason, "missing")

    def test_empty_file(self):
        path = self.root / "empty.zip"
        path.write_bytes(b"")
        ok, reason = panel.validate_zip(path, "m.csv")
        self.assertFalse(ok)
        self.assertEqual(reason, "empty")

    def test_truncated_archive(self):
        source = self.root / "full.zip"
        _write_zip(source, "m.csv")
        path = self.root / "truncated.zip"
        path.write_bytes(source.read_bytes()[: panel.MIN_PLAUSIBLE_BYTES + 200])
        ok, reason = panel.validate_zip(path, "m.csv")
        self.assertFalse(ok)
        self.assertEqual(reason, "bad_zip")

    def test_valid_archive_missing_expected_member(self):
        path = self.root / "other.zip"
        _write_zip(path, "other.csv")
        ok, reason = panel.validate_zip(path, "expected.csv")
        self.assertFalse(ok)
        self.assertEqual(reason, "member_missing")

    def test_valid_matching_archive(self):
        path = self.root / "good.zip"
        _write_zip(path, "m.csv")
        ok, reason = panel.validate_zip(path, "m.csv")
        self.assertTrue(ok)
        self.assertEqual(reason, "ok")


class NoDownloadCliTests(unittest.TestCase):
    def test_empty_sandbox_reports_all_blocked_and_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp) / "panel_sandbox"
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = panel.main(["--dest", str(sandbox), "--no-download"])
            self.assertEqual(code, 2)

            report = json.loads(
                (sandbox / panel.STATUS_DIRNAME / panel.COMPLETENESS_JSON).read_text(
                    encoding="utf-8"
                )
            )
            self.assertFalse(report["overall_complete"])
            self.assertTrue(
                all(
                    report["cells"][state][month] == "BLOCK"
                    for state in panel.STATES
                    for month in panel.MONTHS
                )
            )
            self.assertEqual(report["totals"]["files_ok"], 0)
            output = buffer.getvalue()
            self.assertIn("BLOCK", output)
            self.assertIn(f"0/{report['expected_files']} files ok", output)


if __name__ == "__main__":
    unittest.main()
