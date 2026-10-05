"""Tests for the one-shot out-of-time script (scripts/evaluate_out_of_time_once.py) on a synthetic repository.

Nothing here reads the real data/ or scores a real month. The pre-registration, the AutoML search file and
the Artifact 7 inputs are the committed ones; the panel is synthetic:
    python -m unittest discover -s tests -p test_out_of_time_script.py
"""

import errno
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "final_model"))
sys.path.insert(0, str(ROOT / "tests"))
import config  # noqa: E402
import out_of_time as oot  # noqa: E402
from test_out_of_time import synthetic_frame  # noqa: E402

spec = importlib.util.spec_from_file_location("evaluate_out_of_time_once", ROOT / "scripts" / "evaluate_out_of_time_once.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

COPIED = [config.PREREGISTRATION_PATH, config.AUTOML_SEARCH_PATH, config.SENSITIVITY_DECLARATION_PATH,
          config.DECISION_RULE_PATH, config.RF_FROZEN_CONFIG_PATH, config.SEALED_LOCK_PATH]


def make_repo(root: Path) -> pd.DataFrame:
    """A synthetic repository: committed registration files plus a 100-municipality panel with 93 sealed."""
    for rel in COPIED:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, root / rel)
    frame = synthetic_frame(0, municipalities=100, sealed=93)
    manifest = frame[[config.GROUP_COLUMN, config.STATE_COLUMN, config.SPLIT_COLUMN]].drop_duplicates()
    (root / "data" / "interim" / "panel_2025").mkdir(parents=True)
    manifest.to_csv(root / config.SPLIT_MANIFEST_PATH, index=False)
    frame.to_csv(root / oot.FIT_FILE, index=False)
    for i, month in enumerate(config.TEST_MONTHS):
        synthetic_frame(i + 1, municipalities=100, sealed=93).to_csv(root / oot.PANEL_DIR / oot.PANEL_FILE.format(month=month), index=False)
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for args in (["init", "-q"], ["add", "assets"], ["commit", "-q", "-m", "register"]):
        subprocess.run(["git", *args], cwd=root, check=True, env=env, capture_output=True)
    return frame


def passing_reproduction(fit_df, repo):
    return pd.DataFrame({"candidate": ["x"], "reproduced": [1.0], "art7": [1.0], "abs_diff": [0.0],
                         "tolerance": [1e-4], "within_tolerance": [True]})


class PreregistrationTest(unittest.TestCase):
    def test_the_committed_registration_agrees_with_the_code(self):
        self.assertEqual(oot.check_preregistration(ROOT)["artifact"], "preregistration_art8")

    def test_a_changed_value_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in COPIED:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / rel, root / rel)
            path = root / config.PREREGISTRATION_PATH
            pre = json.loads(path.read_text(encoding="utf-8"))
            pre["test_scope"]["months"] = ["202508", "202509"]
            pre["art7_inputs"]["rf_frozen_config.json"]["sha256_lf"] = "0" * 64
            path.write_text(json.dumps(pre), encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                oot.check_preregistration(root)
            self.assertIn("test months", str(caught.exception))
            self.assertIn("rf_frozen_config.json", str(caught.exception))

    def test_a_changed_sealed_count_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in COPIED:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / rel, root / rel)
            path = root / config.PREREGISTRATION_PATH
            pre = json.loads(path.read_text(encoding="utf-8"))
            pre["test_scope"]["secondary_populations"][1] = "sealed-municipality subset only (42 municipalities)"
            path.write_text(json.dumps(pre), encoding="utf-8")
            with self.assertRaises(ValueError) as caught:
                oot.check_preregistration(root)
            self.assertIn("sealed municipalities", str(caught.exception))
            self.assertEqual(oot.registered_sealed_count(json.loads((ROOT / config.PREREGISTRATION_PATH).read_text(encoding="utf-8"))), 93)
        loose = {"test_scope": {"secondary_populations": ["not sealed at all (7 municipalities)"]}}
        with self.assertRaises(ValueError):  # the pattern is exact, not just "sealed" plus a number
            oot.registered_sealed_count(loose)

    def test_a_missing_git_binary_is_a_failure_not_uncommitted(self):
        with mock.patch.object(oot.subprocess, "run", side_effect=FileNotFoundError("git")):
            with self.assertRaises(RuntimeError):
                oot.git_state(ROOT, [config.PREREGISTRATION_PATH])

    def test_a_git_failure_is_not_reported_as_uncommitted(self):
        with tempfile.TemporaryDirectory() as tmp:  # not a git repository
            with self.assertRaises(RuntimeError):
                oot.git_state(Path(tmp), [config.PREREGISTRATION_PATH])

    def test_a_malformed_declaration_fails_in_preflight_not_later(self):
        def broken(change):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / config.SENSITIVITY_DECLARATION_PATH
                path.parent.mkdir(parents=True)
                declaration = json.loads((ROOT / config.SENSITIVITY_DECLARATION_PATH).read_text(encoding="utf-8"))
                change(declaration)
                path.write_text(json.dumps(declaration), encoding="utf-8")
                with self.assertRaises(ValueError):
                    oot.load_sensitivity_declaration(root)
        broken(lambda d: d["analysis"].update(months=[]))  # empty month subset
        broken(lambda d: d["analysis"].update(months=["202507"]))  # not a test month
        broken(lambda d: d["volume_diagnostic"].update(reference_months=[]))
        broken(lambda d: d["volume_diagnostic"].update(reference_months=["202601"]))
        broken(lambda d: d["volume_diagnostic"].update(flag_below_ratio=1.5))  # ratio bounds
        broken(lambda d: d["volume_diagnostic"].update(flag_below_ratio=0))
        broken(lambda d: d["volume_diagnostic"].pop("reference_months"))  # a key the analysis reads
        broken(lambda d: d.pop("analysis"))

    def test_the_declaration_is_validated(self):
        declaration = oot.load_sensitivity_declaration(ROOT)
        self.assertEqual(declaration["analysis"]["months"], ["202508", "202509", "202510"])
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                oot.load_sensitivity_declaration(Path(tmp))

    def test_the_lock_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock.json"
            with mock.patch.object(os, "fsync", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    oot.write_lock_atomic(path, "{}")
            self.assertEqual(list(Path(tmp).iterdir()), [])  # no truncated lock and no temporary file left
            oot.write_lock_atomic(path, '{"a": 1}\n')
            with self.assertRaises(FileExistsError):
                oot.write_lock_atomic(path, '{"a": 2}\n')
            self.assertEqual(path.read_text(encoding="utf-8"), '{"a": 1}\n')
            oot.write_lock_atomic(path, '{"a": 3}\n', force=True)
            self.assertEqual(path.read_text(encoding="utf-8"), '{"a": 3}\n')
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["lock.json"])

    def test_the_lock_write_falls_back_where_hard_links_are_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock.json"
            with mock.patch.object(os, "link", side_effect=OSError(errno.EPERM, "no hard links")):
                oot.write_lock_atomic(path, '{"a": 1}\n')
                self.assertEqual(path.read_text(encoding="utf-8"), '{"a": 1}\n')
                with self.assertRaises(FileExistsError):  # still create-once
                    oot.write_lock_atomic(path, '{"a": 2}\n')
            self.assertEqual(path.read_text(encoding="utf-8"), '{"a": 1}\n')
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["lock.json"])

    def test_the_automl_refit_is_checked_against_its_recorded_cv_score(self):
        frame = synthetic_frame(0)
        fit_df = frame[frame[config.SPLIT_COLUMN] == oot.DEVELOPMENT].reset_index(drop=True)
        champion = dict(config.load_automl_candidate(ROOT))
        row = oot.reproduce_automl_cv(fit_df, ROOT).iloc[0]
        self.assertEqual(row["candidate"], oot.decision_rule.AUTOML)
        self.assertFalse(row["within_tolerance"])  # synthetic data cannot match the real recorded score
        champion["cv_exposure_weighted_mae"] = float(row["reproduced"])
        with mock.patch.object(config, "load_automl_candidate", return_value=champion):
            self.assertTrue(oot.reproduce_automl_cv(fit_df, ROOT).iloc[0]["within_tolerance"])
        champion["cv_exposure_weighted_mae"] = float(row["reproduced"]) + 0.5
        with mock.patch.object(config, "load_automl_candidate", return_value=champion):
            self.assertFalse(oot.reproduce_automl_cv(fit_df, ROOT).iloc[0]["within_tolerance"])
        with mock.patch.object(config, "load_automl_candidate", return_value=None):
            self.assertTrue(oot.reproduce_automl_cv(fit_df, ROOT).empty)

    def test_hashes_ignore_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.txt", Path(tmp) / "b.txt"
            a.write_bytes(b"x\ny\n")
            b.write_bytes(b"x\r\ny\r\n")
            self.assertEqual(oot.sha256_lf(a), oot.sha256_lf(b))


@unittest.skipUnless(shutil.which("git"), "the one-shot tests build a throwaway git repository and need the git binary")
class OneShotTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.frame = make_repo(self.repo)
        self.lock = self.repo / config.OUT_OF_TIME_LOCK_PATH
        patcher = mock.patch.object(oot, "EXPECTED_MUNICIPALITIES", 100)  # the synthetic split has 100 municipalities
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self._tmp.cleanup()

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_out_of_time_once.py"), "--repo", str(self.repo), *args],
                              capture_output=True, text=True)

    def test_the_run_writes_the_lock_once_and_the_second_run_refuses(self):
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction):
            self.assertEqual(script.one_shot(self.repo, force=False), 0)
        lock = json.loads(self.lock.read_text(encoding="utf-8"))
        self.assertIn(lock["decision"]["selected"], lock["decision"]["challengers"].keys() | {config.BENCHMARK})
        self.assertEqual(lock["decision"]["months"], list(config.TEST_MONTHS))
        self.assertEqual(lock["preregistration"]["sha256_lf"], oot.sha256_lf(self.repo / config.PREREGISTRATION_PATH))
        self.assertEqual(lock["automl_search"]["sha256_lf"], oot.sha256_lf(self.repo / config.AUTOML_SEARCH_PATH))
        for month in config.TEST_MONTHS:
            path = self.repo / oot.PANEL_DIR / oot.PANEL_FILE.format(month=month)
            self.assertEqual(lock["months"][month]["sha256_lf"], oot.sha256_lf(path))
            self.assertTrue(lock["months"][month]["passed_completeness_gate"])
        self.assertEqual(lock["blocked_months"], [])
        self.assertEqual(lock["fit"]["month"], config.FIT_MONTH)
        self.assertEqual(lock["sensitivity_declaration"]["sha256_lf"], oot.sha256_lf(self.repo / config.SENSITIVITY_DECLARATION_PATH))
        self.assertEqual(lock["split_manifest"]["sha256_lf"], oot.sha256_lf(self.repo / config.SPLIT_MANIFEST_PATH))
        reported = lock["reported_not_deciding"]
        self.assertEqual(reported["sensitivity"]["months"], ["202508", "202509", "202510"])
        self.assertEqual(reported["sensitivity"]["role"], "reported, not deciding")
        self.assertTrue(reported["volume_diagnostics"]["available"])
        self.assertEqual(len(reported["dispersion_range"]), 7)
        self.assertEqual({r["candidate"] for r in reported["calibration_by_state"]}, set(lock["decision"]["challengers"]) | {config.BENCHMARK})
        before = self.lock.read_bytes()
        second = self.run_script()
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("Refusing", second.stderr + second.stdout)
        self.assertEqual(self.lock.read_bytes(), before)  # untouched

    def test_a_dry_run_scores_no_test_month_and_writes_nothing(self):
        scored = []
        real = oot.score_months

        def spy(predictors, months):
            scored.append(sorted(months))
            return real(predictors, months)

        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction), \
                mock.patch.object(oot, "score_months", spy):
            self.assertEqual(script.dry_run(self.repo), 0)
        self.assertEqual(scored, [[config.FIT_MONTH]])  # only the July stand-in, never an Aug-Dec month
        self.assertFalse(self.lock.exists())

    def test_the_registered_files_must_be_committed_and_unmodified(self):
        with (self.repo / config.PREREGISTRATION_PATH).open("a", encoding="utf-8") as handle:
            handle.write("\n")
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction):
            with self.assertRaises(SystemExit) as caught:
                script.one_shot(self.repo, force=False)
        self.assertIn("committed and unmodified", str(caught.exception))
        self.assertFalse(self.lock.exists())

    def test_a_failed_reproduction_stops_before_any_scoring(self):
        failing = lambda fit_df, repo: passing_reproduction(fit_df, repo).assign(within_tolerance=False)  # noqa: E731
        with mock.patch.object(oot, "reproduce_art7_development", failing), mock.patch.object(oot, "score_months") as score:
            with self.assertRaises(SystemExit):
                script.one_shot(self.repo, force=False)
        score.assert_not_called()
        self.assertFalse(self.lock.exists())

    def test_blocked_months_are_recorded_and_drop_out_of_the_decision(self):
        (self.repo / oot.PANEL_DIR / oot.PANEL_FILE.format(month="202511")).write_text("")
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction):
            script.one_shot(self.repo, force=False)
        lock = json.loads(self.lock.read_text(encoding="utf-8"))
        self.assertEqual([b["month"] for b in lock["blocked_months"]], ["202511"])
        self.assertEqual(lock["decision"]["months"], ["202508", "202509", "202510", "202512"])
        self.assertFalse(lock["months"]["202511"]["passed_completeness_gate"])

    def test_every_month_blocked_writes_the_registered_fallback(self):
        for month in config.TEST_MONTHS:
            (self.repo / oot.PANEL_DIR / oot.PANEL_FILE.format(month=month)).write_text("")
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction), \
                mock.patch.object(oot, "score_months") as score:
            self.assertEqual(script.one_shot(self.repo, force=False), 0)
        score.assert_not_called()
        lock = json.loads(self.lock.read_text(encoding="utf-8"))
        self.assertEqual(lock["decision"]["selected"], config.BENCHMARK)
        self.assertEqual(lock["decision"]["n_months"], 0)
        self.assertEqual(len(lock["blocked_months"]), 5)
        self.assertEqual(lock["results"], [])

    def test_the_declaration_must_be_committed_and_unmodified(self):
        with (self.repo / config.SENSITIVITY_DECLARATION_PATH).open("a", encoding="utf-8") as handle:
            handle.write("\n")
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction):
            with self.assertRaises(SystemExit) as caught:
                script.one_shot(self.repo, force=False)
        self.assertIn(str(config.SENSITIVITY_DECLARATION_PATH), str(caught.exception))
        self.assertFalse(self.lock.exists())

    def test_the_cheap_git_refusal_comes_before_any_loading(self):
        with (self.repo / config.PREREGISTRATION_PATH).open("a", encoding="utf-8") as handle:
            handle.write("\n")
        with mock.patch.object(oot, "load_test_months", side_effect=AssertionError("loaded before the git check")):
            with self.assertRaises(SystemExit):
                script.one_shot(self.repo, force=False)

    def test_a_missing_declaration_stops_the_run(self):
        (self.repo / config.SENSITIVITY_DECLARATION_PATH).unlink()
        with mock.patch.object(oot, "reproduce_art7_development", passing_reproduction):
            with self.assertRaises(SystemExit):  # git sees it as modified (deleted) first
                script.one_shot(self.repo, force=False)
        self.assertFalse(self.lock.exists())


if __name__ == "__main__":
    unittest.main()
