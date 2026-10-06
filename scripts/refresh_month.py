#!/usr/bin/env python3
"""Refresh one 2025 month end to end, from the raw ANS feedstock to its month prediction base (#209).

`pixi run refresh-month --month 202512` takes a single 2025 month and reuses the existing pipeline:

- download that month's archives through `build_monthly_panel_2025.process` (valid archives are
  reused; `--no-download` forbids the network and `--force` refetches every archive);
- upsert the month into the part-1 completeness report, leaving every other month verbatim;
- apply the part-2 month gate (`month_source_records` + `assess_month`): a month with a missing or
  invalid required file is blocked and never zero-filled;
- rebuild the month's V2 modeling table with the frozen recipe (`rebuild.load_manifest` plus
  `build_panel_v2_2025.build_month`);
- run the content gate on the rebuilt table (`out_of_time.coverage_problems`);
- score the month with the committed operational rate table (`final_decision.load_operational_table`
  plus `scoring.predict(..., "OPERATIONAL")`) and re-check the scoring contract on this month;
- export `outputs/refresh_month_<month>.csv` (the V2 table without `split`, plus a
  `reference_month` column) so it feeds `POST /datasets` without any manual reshaping. For a
  `config.TEST_MONTHS` month the upload must pass `prediction_origin="OPERATIONAL"` (the dashboard
  defaults it to `OUT_OF_TIME`); the run prints that requirement, since the export carries no origin
  column;
- merge only this month into the committed panel manifest
  (`assets/modeling/manifests/panel_2025_manifest.json`).

A month is blocked (exit 2) when a required archive is missing or invalid, when the content gate
finds a gap, or when the V2 build fails on the month's own data. A missing or unusable frozen
dependency (operational table, recipe manifest, split manifest, panel manifest) stops the run
(exit 1). A scoring-contract or export-contract failure on the built month exits 3. Exit 0 only when
the month is built and its export is written. No raw or row-level data is ever committed: the export
lives under the Git-ignored `outputs/`, written atomically and removed if the run fails. The locked
July month (202507) is never rebuilt by this pipeline.

Argparse usage errors (an unknown flag, or `--no-download` with `--force`) exit 2, and an unknown
`--month` exits 1; those collide with the pipeline's fatal (1) and blocked (2) codes and are told
apart only by the stderr message.

Usage
    pixi run refresh-month --month 202512
    python scripts/refresh_month.py --month 202512 --no-download
    python scripts/refresh_month.py --month 202512 --force
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
FINAL_MODEL_DIR = REPO_ROOT / "src" / "final_model"
# `final_model` first so its `config.py`/`scoring.py` always win, then the scripts and the repo root.
for _path in (str(REPO_ROOT), str(SCRIPTS_DIR), str(FINAL_MODEL_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import build_monthly_panel_2025 as panel  # noqa: E402
import build_panel_v2_2025 as build  # noqa: E402
import config  # noqa: E402
import final_decision as fd  # noqa: E402
import out_of_time as oot  # noqa: E402
import rebuild_modeling_dataset_v2_202507 as rebuild  # noqa: E402
import scoring  # noqa: E402

ISSUE = "#209"
EXPORT_DIR = Path("outputs")
EXPORT_NAME = "refresh_month_{month}.csv"
# The dashboard ingest shape (`dashboard/backend/app/ingest.py`): the V2 columns without `split`,
# plus `reference_month`; `rate_per_link` is optional there but kept here for provenance.
EXPORT_COLUMNS = [
    "CD_MUNICIPIO_BENEFICIARIO",
    "SG_UF_BENEFICIARIO",
    "category",
    "age_bucket",
    "SEXO",
    "QT_BENEFICIARIO_ATIVO",
    "claim_count",
    "rate_per_1000",
    "reference_month",
    "rate_per_link",
]
# Ingest tolerance for `rate_per_1000 == claim_count / exposure * 1000` (ingest.py:188).
RATE_TOLERANCE = 1e-3
# The scoring contract's expected-events identity, as in build_prediction_base.py.
IDENTITY_ATOL = 1e-9
IDENTITY_RTOL = 1e-12
MUNICIPIO_PATTERN = r"^\d{6,7}$"
# `expected_sources` returns the same five archives for every (state, month) cell.
SOURCES_PER_CELL = len(panel.expected_sources(panel.STATES[0], panel.MONTHS[0]))


class BlockedMonth(RuntimeError):
    """The month cannot produce a prediction base; the caller reports it and exits non-zero."""


class ScoringContractError(AssertionError):
    """A scoring-contract check failed; the run must not produce a deliverable."""


# --- (a) download --------------------------------------------------------------------------------
def download_month(
    panel_dir: Path, month: str, *, download: bool, force: bool
) -> list[dict]:
    """Ensure the month's archives are present and valid; return one dict per expected source.

    Reuses `build_monthly_panel_2025`, so the default reuses valid archives, `download=False` never
    touches the network and `force=True` refetches. Any per-file failure is recorded, not raised.
    """
    results = []
    for state in panel.STATES:
        results.extend(
            panel.process(
                state, month, panel_dir=panel_dir, download=download, force=force
            )
        )
    return [result.to_dict() for result in results]


# --- (b) completeness report upsert --------------------------------------------------------------
def summarize_records(files: list[dict]) -> dict:
    """Mirror of `panel.summarize` over the completeness report's record dicts.

    The record shape is exactly `build_monthly_panel_2025.FileResult.to_dict()`, so the report keeps
    the same contract while only the target month's records are replaced.
    """
    cells = {
        state: {month: "BLOCK" for month in panel.MONTHS} for state in panel.STATES
    }
    grouped: dict[tuple[str, str], list[dict]] = {}
    for record in files:
        grouped.setdefault((record["state"], record["month"]), []).append(record)
    for (state, month), group in grouped.items():
        if state in cells and month in cells[state]:
            cells[state][month] = (
                "BLOCK" if any(not r.get("ok") for r in group) else "ok"
            )

    states_detail = {}
    for state in panel.STATES:
        complete = sum(1 for month in panel.MONTHS if cells[state][month] == "ok")
        states_detail[state] = {
            "months_ok": complete,
            "months_blocked": len(panel.MONTHS) - complete,
        }
    months_detail = {}
    for month in panel.MONTHS:
        complete = sum(1 for state in panel.STATES if cells[state][month] == "ok")
        months_detail[month] = {
            "states_ok": complete,
            "states_blocked": len(panel.STATES) - complete,
        }

    expected_files = len(panel.STATES) * len(panel.MONTHS) * SOURCES_PER_CELL
    overall_complete = len(files) == expected_files and all(r.get("ok") for r in files)

    return {
        "panel": "2025",
        "states": panel.STATES,
        "months": panel.MONTHS,
        "expected_files": expected_files,
        "cells": cells,
        "states_detail": states_detail,
        "months_detail": months_detail,
        "files": files,
        "totals": {
            "files": len(files),
            "files_ok": sum(1 for r in files if r.get("ok")),
            "files_blocked": sum(1 for r in files if not r.get("ok")),
            "cells_ok": sum(
                1
                for state in panel.STATES
                for month in panel.MONTHS
                if cells[state][month] == "ok"
            ),
            "cells_blocked": sum(
                1
                for state in panel.STATES
                for month in panel.MONTHS
                if cells[state][month] == "BLOCK"
            ),
            "months_ok": sum(
                1
                for month in panel.MONTHS
                if months_detail[month]["states_blocked"] == 0
            ),
            "months_blocked": sum(
                1
                for month in panel.MONTHS
                if months_detail[month]["states_blocked"] > 0
            ),
        },
        "overall_complete": overall_complete,
    }


def upsert_month_records(report: dict, month: str, records: list[dict]) -> dict:
    """Replace the target month's records in `report` and recompute the whole completeness contract.

    Every non-target record is kept verbatim, so a report built by a full part-1 run is not reduced
    to the refreshed month.
    """
    kept = [
        record for record in report.get("files", []) if record.get("month") != month
    ]
    return summarize_records(kept + records)


def upsert_report_file(panel_dir: Path, month: str, records: list[dict]) -> dict:
    """Upsert the target month into the on-disk completeness report (or a fresh one)."""
    status_dir = panel_dir / panel.STATUS_DIRNAME
    json_path = status_dir / panel.COMPLETENESS_JSON
    if json_path.exists():
        report = json.loads(json_path.read_text(encoding="utf-8"))
    else:
        report = {}
    summary = upsert_month_records(report, month, records)
    status_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (status_dir / panel.COMPLETENESS_MD).write_text(
        panel.render_markdown(summary), encoding="utf-8"
    )
    return summary


# --- (f) month scoring contract ------------------------------------------------------------------
def check_month_scoring(
    monthly: pd.DataFrame, table: scoring.RateTable, scored: pd.DataFrame
) -> dict:
    """The scoring-contract invariants `scoring.py` states, re-checked on one month.

    Mirrors `build_prediction_base.assert_scoring_contract` and adds the grain and origin checks the
    month path needs. Raises `ScoringContractError` on any violation; nothing here is a model metric.
    """
    if len(scored) != len(monthly) or not scored.index.equals(monthly.index):
        raise ScoringContractError(
            "the scored frame does not align row for row with the month"
        )

    exposure = monthly[config.EXPOSURE_COLUMN].to_numpy(dtype=float)
    rate = scored["predicted_rate_per_1000"].to_numpy(dtype=float)
    events = scored["predicted_expected_events"].to_numpy(dtype=float)

    expected = rate / scoring.RATE_SCALE * exposure
    close = np.isclose(events, expected, atol=IDENTITY_ATOL, rtol=IDENTITY_RTOL)
    if not close.all():
        raise ScoringContractError(
            f"{int((~close).sum())} row(s) break predicted_rate_per_1000 / 1000 * exposure"
        )

    for name, values in (
        ("predicted_rate_per_1000", rate),
        ("predicted_expected_events", events),
    ):
        bad = ~np.isfinite(values) | (values < 0)
        if bad.any():
            raise ScoringContractError(
                f"{name} has {int(bad.sum())} non-finite or negative value(s)"
            )

    if (scored["prediction_origin"] != fd.OPERATIONAL_ORIGIN).any():
        raise ScoringContractError(
            f"every row must carry prediction_origin {fd.OPERATIONAL_ORIGIN}"
        )
    if (scored["evidence_type"] != "MODEL_PREDICTED").any():
        raise ScoringContractError("every row must carry evidence_type MODEL_PREDICTED")

    zero = exposure == 0
    if zero.any() and not bool((events[zero] == 0).all()):
        raise ScoringContractError(
            "a zero-exposure row carries non-zero expected events"
        )

    flagged = scored["out_of_support_flag"].to_numpy(dtype=bool)
    should_flag = (
        scored["fallback_level"] == scoring.FALLBACK_TABLE_MEAN
    ).to_numpy() | zero
    if not bool((flagged == should_flag).all()):
        raise ScoringContractError(
            "out_of_support_flag disagrees with the fallback level and the exposure"
        )

    levels = sorted(
        set(scored["fallback_level"])
        - {scoring.FALLBACK_STRATUM, scoring.FALLBACK_TABLE_MEAN}
    )
    if levels:
        raise ScoringContractError(f"undeclared fallback level(s): {levels}")

    keys = [config.GROUP_COLUMN, "category", "age_bucket", "SEXO"]
    if monthly.duplicated(subset=keys).any():
        raise ScoringContractError(
            "the month repeats a municipality, service, age bucket and sex cell"
        )

    return {
        "rows": int(len(scored)),
        "strata": int(len(table.rates)),
        "zero_exposure_rows": int(zero.sum()),
        "table_mean_fallback_rows": int(
            (scored["fallback_level"] == scoring.FALLBACK_TABLE_MEAN).sum()
        ),
        "out_of_support_rows": int(flagged.sum()),
        "total_expected_events": float(events.sum()),
    }


# --- (g) export ----------------------------------------------------------------------------------
def build_export_frame(monthly: pd.DataFrame, month: str) -> pd.DataFrame:
    """The deliverable: the V2 table without `split`, plus `reference_month`, in ingest order."""
    frame = monthly.drop(columns=[config.SPLIT_COLUMN], errors="ignore").copy()
    frame["reference_month"] = month
    return frame[EXPORT_COLUMNS]


def validate_export_frame(frame: pd.DataFrame, month: str) -> None:
    """The export must feed `POST /datasets` as is; raises on any contract violation."""
    if list(frame.columns) != EXPORT_COLUMNS:
        raise ScoringContractError(
            f"export columns are {list(frame.columns)}, expected {EXPORT_COLUMNS}"
        )
    if len(frame) == 0:
        raise ScoringContractError("the export has no rows")
    if config.SPLIT_COLUMN in frame.columns:
        raise ScoringContractError("the export must not carry the split column")

    months = set(frame["reference_month"].astype(str))
    if months != {month}:
        raise ScoringContractError(
            f"the export must hold a single reference_month {month}, found {sorted(months)}"
        )

    codes = frame[config.GROUP_COLUMN].astype(str)
    invalid = ~codes.str.fullmatch(MUNICIPIO_PATTERN)
    if invalid.any():
        sample = sorted(set(codes[invalid]))[:6]
        raise ScoringContractError(
            f"{config.GROUP_COLUMN} must be a 6 or 7 digit code; offenders: {sample}"
        )

    exposure = pd.to_numeric(frame[config.EXPOSURE_COLUMN], errors="coerce")
    claim = pd.to_numeric(frame["claim_count"], errors="coerce")
    rate = pd.to_numeric(frame[config.TARGET_COLUMN], errors="coerce")
    for name, values in (
        (config.EXPOSURE_COLUMN, exposure),
        ("claim_count", claim),
        (config.TARGET_COLUMN, rate),
    ):
        if values.isna().any() or (values < 0).any():
            raise ScoringContractError(
                f"{name} must be present, numeric and non-negative"
            )
    if (exposure % 1 != 0).any() or (claim % 1 != 0).any():
        raise ScoringContractError("exposure and claim_count must be whole numbers")
    positive = exposure > 0
    expected = claim / exposure.where(positive) * 1000
    if (positive & ((rate - expected).abs() > RATE_TOLERANCE)).any():
        raise ScoringContractError(
            f"{config.TARGET_COLUMN} does not match claim_count / {config.EXPOSURE_COLUMN} * 1000"
        )

    for column, allowed in (
        (config.STATE_COLUMN, oot.STATES),
        ("category", config.SERVICES),
        ("age_bucket", oot.AGE_BUCKETS),
        ("SEXO", oot.SEXES),
    ):
        unknown = sorted(set(frame[column].astype(str)) - set(allowed))
        if unknown:
            raise ScoringContractError(
                f"{column} has values outside the known domain: {unknown}"
            )

    keys = frame[[config.GROUP_COLUMN, "category", "age_bucket", "SEXO"]]
    if keys.duplicated().any():
        raise ScoringContractError(
            "the export repeats a municipality, service, age bucket and sex cell"
        )


def upload_origin_notice(month: str) -> str | None:
    """The origin a refreshed `config.TEST_MONTHS` month must be uploaded with, else None.

    The export is the V2 shape plus `reference_month` and carries no origin column, so the origin is
    a `POST /datasets` parameter. `dashboard/backend/app/ingest.py` defaults a test-window month to
    `OUT_OF_TIME`, contradicting the refresh policy (`OPERATIONAL`); the caller must override it.
    """
    if month not in config.TEST_MONTHS:
        return None
    return (
        f"[origin] {month} is inside the pre-registered out-of-time test window: POST /datasets "
        'must pass prediction_origin="OPERATIONAL" (the dashboard default, OUT_OF_TIME, would '
        "mislabel it; the export carries no origin column)."
    )


# --- (h) manifest merge --------------------------------------------------------------------------
def merge_manifest_month(
    manifest: dict,
    month: str,
    monthly: pd.DataFrame,
    source_records: list[dict],
    part1_overall_complete: bool,
) -> dict:
    """Return the manifest with only `month` replaced; every other field is preserved.

    `source_records` is `build_panel_v2_2025.month_source_records` output (the `used`-marked records,
    without the part-1 `url`), matching the manifest's existing `source_files` shape.
    """
    payload = json.loads(json.dumps(manifest))
    months = dict(payload.get("months", {}))
    months[month] = {
        "status": "built",
        "reason": "",
        "source_files": source_records,
        **build.month_snapshot(monthly),
    }
    payload["months"] = months
    payload["reference_months"] = sorted(months)
    payload["totals"] = {
        "months": len(months),
        "months_built": sum(
            1 for entry in months.values() if entry["status"] == "built"
        ),
        "months_blocked": sum(
            1 for entry in months.values() if entry["status"] == "BLOCK"
        ),
    }
    payload["part1_overall_complete"] = bool(part1_overall_complete)
    return payload


# --- run -----------------------------------------------------------------------------------------
def run_month(
    repo: Path,
    month: str,
    *,
    dest: str | None = None,
    no_download: bool = False,
    force: bool = False,
) -> dict:
    """Run the whole refresh for one month; returns a small summary or raises.

    The export is written atomically and removed on any failure, so a blocked or crashed run never
    leaves a stale month base at the canonical path.
    """
    export_path = repo / EXPORT_DIR / EXPORT_NAME.format(month=month)
    try:
        return _refresh_month(
            repo, month, export_path, dest=dest, no_download=no_download, force=force
        )
    except BaseException:
        try:
            export_path.unlink(missing_ok=True)
        except OSError:
            # the cleanup must never mask the failure it is unwinding
            pass
        raise


def _refresh_month(
    repo: Path,
    month: str,
    export_path: Path,
    *,
    dest: str | None = None,
    no_download: bool = False,
    force: bool = False,
) -> dict:
    """The refresh pipeline; `run_month` owns the export cleanup."""
    if month == build.JULY:
        raise SystemExit(
            f"{month} is the locked July month: refresh-month never rebuilds it, because its locked "
            "table, sha256 and equality flags anchor the pre-registration. Run "
            "`pixi run build-panel-v2-2025` if July must genuinely change."
        )
    notice = upload_origin_notice(month)
    if notice:
        print(notice)

    panel_dir = panel.resolve_panel_dir(repo, dest)
    panel_dir.mkdir(parents=True, exist_ok=True)
    out_dir = repo / build.OUT_DIR_REL

    # (a) download + (b) completeness upsert.
    records = download_month(panel_dir, month, download=not no_download, force=force)
    report = upsert_report_file(panel_dir, month, records)
    print(
        f"[report] {month}: {sum(1 for r in records if r['ok'])}/{len(records)} file(s) ok, "
        f"overall_complete={report['overall_complete']}"
    )

    # (c) month gate.
    _, index = build.load_completeness(panel_dir)
    source_records = build.month_source_records(month, panel_dir, index)
    status, reason = build.assess_month(month, source_records)
    if status == "BLOCK":
        raise BlockedMonth(f"{month} failed the month gate: {reason}")

    # (d) V2 build with the frozen recipe.
    try:
        recipe_manifest = rebuild.load_manifest(repo)
    except FileNotFoundError as exc:
        raise SystemExit(f"recipe manifest missing: {exc}") from exc
    split_manifest_path = repo / build.LOCKED_SPLIT_REL
    if not split_manifest_path.exists():
        raise SystemExit(
            f"locked July split manifest missing: {split_manifest_path}. "
            "Run `pixi run rebuild-modeling-v2` first; the panel carries its labels."
        )
    split_manifest = pd.read_csv(split_manifest_path, dtype={config.GROUP_COLUMN: str})
    split_required = {config.GROUP_COLUMN, "split"}
    missing_split = split_required - set(split_manifest.columns)
    if missing_split:
        raise SystemExit(
            f"locked July split manifest {split_manifest_path} lacks {sorted(missing_split)}; "
            "run `pixi run rebuild-modeling-v2` to regenerate it."
        )
    if split_manifest[config.GROUP_COLUMN].duplicated().any():
        raise SystemExit(
            f"locked July split manifest {split_manifest_path} repeats a municipality code; "
            "run `pixi run rebuild-modeling-v2` to regenerate it."
        )
    try:
        monthly = build.build_month(
            repo, panel_dir, out_dir, month, recipe_manifest, split_manifest
        )
    except FileNotFoundError as exc:
        raise SystemExit(f"missing dependency to build {month}: {exc}") from exc
    except (ValueError, KeyError) as exc:
        # a data or recipe failure blocks only that month; infra errors (OSError, ImportError,
        # subprocess failures) still propagate as fatal
        raise BlockedMonth(
            f"{month} failed the V2 build: {type(exc).__name__}: {exc}"
        ) from exc
    print(
        f"[build]  {month}: {len(monthly):,} rows, "
        f"exposure {int(monthly[config.EXPOSURE_COLUMN].sum()):,}, "
        f"events {int(monthly['claim_count'].sum()):,}"
    )

    # (e) content gate.
    problems = oot.coverage_problems(monthly)
    if problems:
        raise BlockedMonth(f"{month} failed the content gate: " + "; ".join(problems))

    # (f) operational scoring + month-level scoring contract.
    try:
        table = fd.load_operational_table(repo)
    except FileNotFoundError as exc:
        raise SystemExit(f"operational rate table missing: {exc}") from exc
    except ValueError as exc:
        raise SystemExit(f"operational rate table is not usable: {exc}") from exc
    try:
        scored = scoring.predict(monthly, table, fd.OPERATIONAL_ORIGIN)
        checks = check_month_scoring(monthly, table, scored)
    except ScoringContractError:
        raise
    except ValueError as exc:
        raise ScoringContractError(
            f"{month} failed the scoring contract: {type(exc).__name__}: {exc}"
        ) from exc
    print(
        f"[score]  {month}: {checks['rows']:,} rows scored, {checks['strata']} strata, "
        f"{checks['out_of_support_rows']} out-of-support row(s)"
    )

    # (g) export.
    export = build_export_frame(monthly, month)
    validate_export_frame(export, month)
    export_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = export_path.with_name(export_path.name + ".tmp")
    try:
        export.to_csv(tmp_path, index=False, lineterminator="\n")
        os.replace(tmp_path, export_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    print(f"[export] {len(export):,} rows -> {export_path}")

    # (h) merge this month into the committed manifest.
    manifest_path = repo / build.MANIFEST_REL
    if not manifest_path.exists():
        raise SystemExit(f"panel manifest missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload = merge_manifest_month(
        manifest, month, monthly, source_records, report["overall_complete"]
    )
    manifest_path.write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    print(
        f"[manifest] {month}: {payload['totals']['months_built']}/"
        f"{payload['totals']['months']} month(s) built -> {manifest_path}"
    )

    return {
        "month": month,
        "export": str(export_path),
        "rows": int(len(export)),
        "municipalities": int(export[config.GROUP_COLUMN].nunique()),
        "scoring": checks,
        "manifest": str(manifest_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--month",
        required=True,
        help="the 2025 month to refresh, YYYYMM (for example 202512)",
    )
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--dest",
        default=None,
        help=f"panel directory (default {panel.PANEL_DIR_REL.as_posix()})",
    )
    parser.add_argument(
        "--no-download", action="store_true", help="validate only, never fetch"
    )
    parser.add_argument(
        "--force", action="store_true", help="re-download every archive even if present"
    )
    args = parser.parse_args(argv)

    if args.no_download and args.force:
        parser.error("--no-download and --force are mutually exclusive")

    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        raise SystemExit(f"Not a Git repository/worktree: {repo}")
    if args.month not in panel.MONTHS:
        raise SystemExit(
            f"unknown month {args.month!r}; expected one of {panel.MONTHS}"
        )

    try:
        summary = run_month(
            repo,
            args.month,
            dest=args.dest,
            no_download=args.no_download,
            force=args.force,
        )
    except BlockedMonth as exc:
        print(f"[BLOCK] {exc}", file=sys.stderr)
        return 2
    except ScoringContractError as exc:
        print(f"[CONTRACT] {exc}", file=sys.stderr)
        return 3

    print(
        f"Refreshed {summary['month']}: {summary['rows']:,} rows across "
        f"{summary['municipalities']} municipalities -> {summary['export']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
