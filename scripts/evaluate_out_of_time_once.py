#!/usr/bin/env python3
"""Run the pre-registered Artifact 8 out-of-time test once and freeze the decision.

Fits the seven pre-registered candidates on the July 2025 development rows, scores them on the five
test months (August to December 2025), applies the pre-registered decision rule exactly as written and
writes `assets/final_model/out_of_time_lock_2025.json` (decision, every metric, and the sha256 of the
pre-registration, of the AutoML search file and of each month file). It refuses to run again once the
lock exists (`--force` only for a deliberate, reported protocol deviation).

    pixi run evaluate-out-of-time -- --dry-run     # every check, no real month scored, nothing written
    pixi run evaluate-out-of-time                  # the one-shot run: scores Aug-Dec 2025 and writes the lock

`--dry-run` is safe to repeat. It checks the pre-registration against the code, loads and checks the five
month files without scoring them, refits the candidates on July development rows, reproduces the Artifact 7
development scores, and rehearses scoring and the decision on the already-consumed July sealed rows as a
stand-in month. It never opens the lock for writing and never scores an Aug-Dec row.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "final_model"))
import config  # noqa: E402
import decision_rule  # noqa: E402
import out_of_time as oot  # noqa: E402


def preflight(repo: Path):
    """Everything that must hold before any month is scored. Returns the pieces the run needs."""
    pre = oot.check_preregistration(repo)
    print("Pre-registration agrees with config.py and the Artifact 7 inputs (margin, months, candidates, hashes).")
    if not (repo / config.AUTOML_SEARCH_PATH).is_file():
        raise SystemExit(f"The AutoML search file is missing ({config.AUTOML_SEARCH_PATH}); the AutoML slot cannot be filled.")

    loaded = oot.load_test_months(repo)
    for month in config.TEST_MONTHS:
        if month in loaded.months:
            df = loaded.months[month]
            print(f"  {month}: passed the completeness gate, {len(df):,} rows, "
                  f"{df[config.GROUP_COLUMN].nunique()} municipalities")
    for blocked in loaded.blocked:
        print(f"  {blocked['month']}: BLOCKED, {'; '.join(blocked['reasons'])}")

    fit_df = oot.load_fit_frame(repo)
    print(f"Fit frame: {config.FIT_MONTH} development rows, {len(fit_df):,} rows, "
          f"{fit_df[config.GROUP_COLUMN].nunique()} municipalities.")
    reproduction = oot.reproduce_art7_development(fit_df, repo)
    print("Artifact 7 development scores reproduced on the July development rows:")
    print(reproduction.to_string(index=False, float_format=lambda v: f"{v:.6f}"))
    if not reproduction["within_tolerance"].all():
        raise SystemExit("The refit candidates do not reproduce the Artifact 7 development scores; nothing was scored.")
    return pre, loaded, fit_df, reproduction


def print_decision(decision: dict) -> None:
    print(f"Months scored: {decision['months']}  blocked: {decision['blocked_months']}")
    print(f"Selected: {decision['selected']}  ({decision['reason']})")
    for name, e in decision["challengers"].items():
        print(f"  {name:<20} pooled {e['pooled']:.4f}  improvement {e['improvement']:+.4f}  "
              f"wins {e['months_won']}/{decision['n_months']}  qualifies: {e['qualifies']}")


def dry_run(repo: Path) -> int:
    _, loaded, fit_df, _ = preflight(repo)
    predictors = oot.fit_candidates(fit_df, repo)
    print(f"All {len(predictors)} candidates fit on the July development rows: {list(predictors)}")

    # Rehearse scoring and the decision on the consumed July sealed rows. These are not test months.
    july = pd.read_csv(repo / oot.FIT_FILE, dtype={config.GROUP_COLUMN: str})
    standin = july[july[config.SPLIT_COLUMN] == oot.SEALED]
    results = oot.score_months(predictors, {config.FIT_MONTH: standin})
    monthly, pooled = oot.primary_inputs(results)
    decision = decision_rule.decide(monthly, pooled, decision_rule.load_rule(repo))
    print("\nRehearsal on the consumed July sealed rows (one stand-in month, so no challenger can qualify):")
    print_decision(decision)

    state = oot.git_state(repo, [config.PREREGISTRATION_PATH, config.AUTOML_SEARCH_PATH])
    unclean = [p for p, ok in state["clean"].items() if not ok]
    print(f"\nGit: HEAD {state['commit']}"
          + (f"; NOT committed and unmodified: {unclean} (the real run would refuse)" if unclean else "; registered files are committed and unmodified."))
    if len(loaded.months) < decision_rule.MIN_MONTHS:
        print(f"WARNING: only {len(loaded.months)} month(s) pass the gate; no challenger could replace the table.")
    print("\nDRY RUN: no Aug-Dec month was scored and nothing was written.")
    return 0


def one_shot(repo: Path, force: bool) -> int:
    lock_path = repo / config.OUT_OF_TIME_LOCK_PATH
    pre, loaded, fit_df, reproduction = preflight(repo)
    state = oot.git_state(repo, [config.PREREGISTRATION_PATH, config.AUTOML_SEARCH_PATH])
    unclean = [p for p, ok in state["clean"].items() if not ok]
    if unclean:
        raise SystemExit(f"Refusing to score: {unclean} must be committed and unmodified, so the registration provably predates the test.")

    predictors = oot.fit_candidates(fit_df, repo)
    results = oot.score_months(predictors, loaded.months)
    monthly, pooled = oot.primary_inputs(results)
    decision = decision_rule.decide(monthly, pooled, decision_rule.load_rule(repo),
                                    blocked_months=[b["month"] for b in loaded.blocked])
    lock = oot.build_lock(repo, pre, loaded, fit_df, results, decision, reproduction, state)

    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w" if force else "x", encoding="utf-8", newline="\n") as handle:  # "x" fails if it exists
        handle.write(json.dumps(lock, indent=2) + "\n")
    print_decision(decision)
    print(f"\nLock written: {lock_path.relative_to(repo)}. The test has been scored; do not run it again.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=REPO)
    parser.add_argument("--dry-run", action="store_true",
                        help="run every check and a rehearsal on July data; score no Aug-Dec month and write nothing")
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing lock: a protocol deviation that must be reported as one")
    args = parser.parse_args()
    repo = args.repo.resolve()

    if args.dry_run:
        return dry_run(repo)
    if (repo / config.OUT_OF_TIME_LOCK_PATH).exists() and not args.force:
        raise SystemExit(
            f"Refusing to score again: the lock already exists ({config.OUT_OF_TIME_LOCK_PATH}). "
            "The out-of-time test is scored exactly once; --force is a protocol deviation and must be reported."
        )
    return one_shot(repo, args.force)


if __name__ == "__main__":
    raise SystemExit(main())
