#!/usr/bin/env python3
"""Build the 2025 monthly V2 modeling tables, part 2 of the Artifact 8 panel (#205).

Part 1 (`scripts/build_monthly_panel_2025.py`, #204) downloads the raw ANS feedstock into
`data/raw/ans/panel_2025/` and writes a completeness contract. This script turns that
feedstock into one V2 modeling table per month by re-running the frozen July recipe
(`execute_historical_cells`) once per month, with `REFERENCE_MONTH`, `ANS_DIR` and
`INTERIM_DIR` overridden. It never computes a model metric.

What it produces (all Git-ignored except the manifest):

- `data/interim/panel_2025/modeling_dataset_v2_2025MM.csv` -- one V2 table per built month.
- `data/interim/panel_2025/modeling_panel_v2_2025.csv` -- the same tables stacked with a
  `reference_month` column.
- `assets/modeling/manifests/panel_2025_manifest.json` -- the committed, non-row-level
  manifest: per-month source hashes, rows, exposure, events and zero-row share.

Discipline:

- A month is built only when every source the recipe reads is present and valid (the
  ambulatorial DET/CONS pair plus that month's census for each state). A month with a
  missing or truncated required file is marked BLOCK with the reason; it is never
  zero-filled and no partial table is written.
- The split label is carried from the locked `municipality_split_manifest_v2_202507.csv`,
  not recomputed, so sealed municipalities stay sealed in every month.
- July is rebuilt through the same path and must equal the locked V2 table on rows,
  exposure and events; the locked files are never overwritten.

Usage:
    pixi run build-panel-v2-2025
    python scripts/build_panel_v2_2025.py --months 202507,202508
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
for _path in (str(SCRIPTS_DIR), str(REPO_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import build_monthly_panel_2025 as panel  # noqa: E402
import rebuild_modeling_dataset_v2_202507 as rebuild  # noqa: E402

STATES = panel.STATES
MONTHS = panel.MONTHS
JULY = "202507"

PANEL_DIR_REL = Path("data") / "raw" / "ans" / "panel_2025"
COMPLETENESS_REL = PANEL_DIR_REL / panel.STATUS_DIRNAME / panel.COMPLETENESS_JSON
OUT_DIR_REL = Path("data") / "interim" / "panel_2025"
STACKED_NAME = "modeling_panel_v2_2025.csv"
MANIFEST_REL = Path("assets") / "modeling" / "manifests" / "panel_2025_manifest.json"

LOCKED_JULY_REL = Path("data") / "interim" / "modeling_dataset_v2_202507.csv"
LOCKED_SPLIT_REL = Path("data") / "interim" / "municipality_split_manifest_v2_202507.csv"

# The TUSS tables cells 13/16/18 read; they do not depend on the month.
TUSS_TABLES = [
    "pda-049-tabela_20_medicamentos.csv",
    "pda-049-tabela_22_procedimentos_e_eventos_em_saude.csv",
    "pda-049-tabela_50_terminologia_de_tipo_de_atendimento.csv",
    "pda-049-tabela_52_terminologia_de_tipo_de_consulta.csv",
]

# The recipe (notebook cell 18) reads only the ambulatorial DET/CONS pair plus the census.
# The hospitalar variants part 1 also downloads are recorded for provenance but not required.
REQUIRED_MARKERS = ("_AMB_DET.csv", "_AMB_CONS.csv", "pda-024-icb-")
TARGET_COLUMNS = [
    "CD_MUNICIPIO_BENEFICIARIO",
    "SG_UF_BENEFICIARIO",
    "category",
    "age_bucket",
    "SEXO",
    "QT_BENEFICIARIO_ATIVO",
    "claim_count",
    "rate_per_link",
    "rate_per_1000",
    "split",
]


def is_required(member_name: str) -> bool:
    return any(marker in member_name for marker in REQUIRED_MARKERS)


def load_completeness(panel_dir: Path) -> dict:
    path = panel_dir / panel.STATUS_DIRNAME / panel.COMPLETENESS_JSON
    if not path.exists():
        raise FileNotFoundError(
            f"Panel completeness report missing: {path}. Run `pixi run build-panel-2025`."
        )
    report = json.loads(path.read_text(encoding="utf-8"))
    index = {}
    for record in report.get("files", []):
        index[(record["state"], record["month"], record["member_name"])] = record
    return report, index


def month_source_records(month: str, panel_dir: Path, index: dict) -> list[dict]:
    """One record per expected archive for the month, with the on-disk validity folded in.

    The `sha256` is taken from the part-1 completeness report; the on-disk re-check is
    size-only, so a file replaced by another of the same size would still pass. Hashing every
    archive on every run was deliberately left out (1 GB re-read); #201's per-month volume
    check is the intended guard against a swapped-but-same-size source.
    """
    records = []
    for state in STATES:
        for source in panel.expected_sources(state, month):
            record = index.get((state, month, source.member_name))
            zip_path = panel_dir / source.zip_rel
            if record is None:
                records.append(
                    {
                        "state": state,
                        "month": month,
                        "kind": source.kind,
                        "member_name": source.member_name,
                        "zip_rel": source.zip_rel,
                        "sha256": None,
                        "size": None,
                        "ok": False,
                        "reason": "absent from the completeness report",
                        "used": is_required(source.member_name),
                    }
                )
                continue
            on_disk = zip_path.exists() and (
                record.get("size") is None or zip_path.stat().st_size == record["size"]
            )
            records.append(
                {
                    "state": state,
                    "month": month,
                    "kind": source.kind,
                    "member_name": source.member_name,
                    "zip_rel": source.zip_rel,
                    "sha256": record.get("sha256"),
                    "size": record.get("size"),
                    "ok": bool(record.get("ok")) and on_disk,
                    "reason": record.get("reason") or ("" if on_disk else "file missing or size changed"),
                    "used": is_required(source.member_name),
                }
            )
    return records


def assess_month(month: str, records: list[dict]) -> tuple[str, str]:
    """(status, reason): BLOCK when any required source is not ok, else ok."""
    blocked = [r for r in records if r["used"] and not r["ok"]]
    if blocked:
        reasons = "; ".join(
            f"{r['state']} {Path(r['member_name']).name} ({r['reason'] or 'invalid'})"
            for r in blocked[:5]
        )
        return "BLOCK", f"{len(blocked)} required file(s) missing or invalid: {reasons}"
    return "ok", ""


def carry_split(monthly, split_manifest):
    """Replace the recipe's recomputed split with the locked July split labels."""
    import pandas as pd

    required = {"CD_MUNICIPIO_BENEFICIARIO", "split"}
    missing = required - set(split_manifest.columns)
    if missing:
        raise KeyError(f"split manifest is missing {sorted(missing)}")
    if split_manifest["CD_MUNICIPIO_BENEFICIARIO"].duplicated().any():
        raise ValueError("split manifest has duplicate municipality codes")
    if "split" in monthly.columns:
        monthly = monthly.drop(columns=["split"])
    merged = monthly.merge(
        split_manifest[["CD_MUNICIPIO_BENEFICIARIO", "split"]],
        on="CD_MUNICIPIO_BENEFICIARIO",
        how="left",
        validate="many_to_one",
    )
    if merged["split"].isna().any():
        missing_munis = sorted(
            merged.loc[merged["split"].isna(), "CD_MUNICIPIO_BENEFICIARIO"].unique()[:5]
        )
        raise ValueError(f"municipality(ies) missing from the July split manifest: {missing_munis}")
    unexpected = set(merged["split"]) - {"development", "sealed_holdout"}
    if unexpected:
        raise ValueError(f"unexpected split values after carrying the manifest: {sorted(unexpected)}")
    return merged[list(TARGET_COLUMNS)]


def month_snapshot(monthly) -> dict:
    claim = monthly["claim_count"]
    return {
        "rows": int(len(monthly)),
        "municipalities": int(monthly["CD_MUNICIPIO_BENEFICIARIO"].nunique()),
        "development_rows": int(monthly["split"].eq("development").sum()),
        "sealed_holdout_rows": int(monthly["split"].eq("sealed_holdout").sum()),
        "exposure": int(monthly["QT_BENEFICIARIO_ATIVO"].sum()),
        "events": int(claim.sum()),
        "zero_row_share": float(claim.eq(0).mean()) if len(monthly) else 0.0,
    }


def july_matches_locked(rebuilt, locked) -> tuple[bool, list[str]]:
    """Row, exposure and event checks the DoD asks for; the locked table is read-only."""
    failures = []
    if list(rebuilt.columns) != list(locked.columns):
        failures.append(f"columns differ: {list(rebuilt.columns)} != {list(locked.columns)}")
        return False, failures
    if len(rebuilt) != len(locked):
        failures.append(f"rows differ: {len(rebuilt)} != {len(locked)}")
    for column in ("QT_BENEFICIARIO_ATIVO", "claim_count"):
        left = int(rebuilt[column].sum())
        right = int(locked[column].sum())
        if left != right:
            failures.append(f"{column} total differs: {left} != {right}")
    return not failures, failures


def july_full_frame_equal(rebuilt, locked) -> bool:
    """Stronger-than-DoD diagnostic: every value, not only rows/exposure/events."""
    import pandas as pd

    try:
        pd.testing.assert_frame_equal(
            rebuilt.reset_index(drop=True), locked.reset_index(drop=True)
        )
        return True
    except AssertionError:
        return False


def prepare_sandbox(repo: Path, panel_dir: Path, month: str, sandbox: Path) -> None:
    """Lay the month's raw files out in the exact tree the historical cells read."""
    tuss_src = repo / "data" / "raw" / "ans" / "tuss" / "extracted"
    tuss_dst = sandbox / "tuss" / "extracted"
    tuss_dst.mkdir(parents=True, exist_ok=True)
    for name in TUSS_TABLES:
        source = tuss_src / name
        if not source.exists():
            raise FileNotFoundError(f"TUSS table missing: {source}")
        shutil.copy2(source, tuss_dst / name)

    for state in STATES:
        for source in panel.expected_sources(state, month):
            if not is_required(source.member_name):
                continue
            zip_path = panel_dir / source.zip_rel
            if not zip_path.exists():
                raise FileNotFoundError(f"required panel archive missing: {zip_path}")
            if source.member_name.endswith("_AMB_DET.csv"):
                target = sandbox / "tiss" / "ambulatorial" / "extracted" / state / source.member_name
            elif source.member_name.endswith("_AMB_CONS.csv"):
                target = (
                    sandbox / "tiss" / "ambulatorial" / "extracted"
                    / f"{state}_CONS" / source.member_name
                )
            elif source.member_name.startswith("pda-024-icb-"):
                target = sandbox / "beneficiarios" / "extracted" / source.member_name
            else:  # pragma: no cover - guarded by REQUIRED_MARKERS
                raise AssertionError(f"unhandled required member {source.member_name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zip_path) as archive:
                with archive.open(source.member_name) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)


def build_month(repo: Path, panel_dir: Path, out_dir: Path, month: str, recipe_manifest: dict, split_manifest):
    """Rebuild one month with the frozen recipe and return its modeling table."""
    import pandas as pd

    with tempfile.TemporaryDirectory(prefix=f"panel-v2-{month}-") as tmp:
        sandbox = Path(tmp) / "ans"
        interim = Path(tmp) / "interim"
        sandbox.mkdir(parents=True)
        prepare_sandbox(repo, panel_dir, month, sandbox)
        rebuild.execute_historical_cells(
            repo,
            recipe_manifest,
            reference_month=month,
            ans_dir=sandbox,
            interim_dir=interim,
            validate_snapshot=(month == JULY),
        )
        produced = interim / f"modeling_dataset_v2_{month}.csv"
        if not produced.exists():
            raise FileNotFoundError(f"recipe did not write {produced}")
        monthly = pd.read_csv(produced, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
    monthly = carry_split(monthly, split_manifest)
    out_dir.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(out_dir / f"modeling_dataset_v2_{month}.csv", index=False)
    return monthly


def stack_months(out_dir: Path, months: list[str]):
    import pandas as pd

    frames = []
    for month in sorted(months):
        frame = pd.read_csv(
            out_dir / f"modeling_dataset_v2_{month}.csv",
            dtype={"CD_MUNICIPIO_BENEFICIARIO": str},
        )
        frame.insert(0, "reference_month", month)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def build_manifest_payload(
    report: dict,
    month_records: dict,
    months: list[str],
    july_equal: bool,
    july_full_frame_equal: bool | None,
    locked_hash: str | None,
) -> dict:
    return {
        "artifact": "panel_2025 V2 modeling tables",
        "issue": "#205",
        "reference_months": sorted(months),
        "generator": {
            "commit": rebuild.COMMIT,
            "notebook": rebuild.NOTEBOOK_PATH,
            "cells": list(rebuild.CELLS),
        },
        "recipe": (
            "execute_historical_cells re-run per month with REFERENCE_MONTH, ANS_DIR and "
            "INTERIM_DIR overridden; split carried from the locked July split manifest"
        ),
        "locked_split_manifest": LOCKED_SPLIT_REL.as_posix(),
        "storage_policy": {
            "commit_rows": False,
            "commit_only_non_row_level_manifest": True,
            "reason": "Monthly V2 tables and the stacked panel are row-level and stay Git-ignored; only this manifest is committed.",
        },
        "source_hash_algorithm": "sha256",
        "source_hashes_note": (
            "Hashes are copied from the part-1 completeness report. `used` marks the three "
            "sources the recipe reads per state; the hospitalar pair is recorded for provenance. "
            "The on-disk re-check is size-only, so a same-size replacement would pass; the "
            "intended guard for a swapped source is #201's per-month volume check."
        ),
        "months": month_records,
        "totals": {
            "months": len(months),
            "months_built": sum(1 for m in month_records.values() if m["status"] == "built"),
            "months_blocked": sum(1 for m in month_records.values() if m["status"] == "BLOCK"),
        },
        "july_equals_locked": july_equal,
        "july_full_frame_equal": july_full_frame_equal,
        "locked_july_sha256": locked_hash,
        "part1_overall_complete": bool(report.get("overall_complete")),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the 2025 V2 panel tables (#205).")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--months",
        default=",".join(MONTHS),
        help="comma-separated months to build (default: all of 2025)",
    )
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        raise SystemExit(f"Not a Git repository/worktree: {repo}")

    months = [m.strip() for m in args.months.split(",") if m.strip()]
    unknown = [m for m in months if m not in MONTHS]
    if unknown:
        raise SystemExit(f"unknown month(s): {unknown}; expected a subset of {MONTHS}")

    panel_dir = repo / PANEL_DIR_REL
    out_dir = repo / OUT_DIR_REL
    report, index = load_completeness(panel_dir)
    recipe_manifest = rebuild.load_manifest(repo)

    split_manifest_path = repo / LOCKED_SPLIT_REL
    if not split_manifest_path.exists():
        raise SystemExit(
            f"Locked July split manifest missing: {split_manifest_path}. "
            "Run `pixi run rebuild-modeling-v2` first; the panel carries its labels."
        )
    import pandas as pd

    split_manifest = pd.read_csv(split_manifest_path, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})

    month_records: dict[str, dict] = {}
    built_months: list[str] = []
    for month in months:
        records = month_source_records(month, panel_dir, index)
        status, reason = assess_month(month, records)
        entry = {
            "status": "BLOCK" if status == "BLOCK" else "built",
            "reason": reason,
            "source_files": records,
        }
        if status == "BLOCK":
            (out_dir / f"modeling_dataset_v2_{month}.csv").unlink(missing_ok=True)
            print(f"[BLOCK] {month}: {reason}")
            month_records[month] = {**entry, "rows": None, "exposure": None, "events": None, "zero_row_share": None}
            continue
        try:
            monthly = build_month(repo, panel_dir, out_dir, month, recipe_manifest, split_manifest)
        except Exception as exc:  # noqa: BLE001 - a bad month is reported, not fatal to the panel
            reason = f"build failed: {type(exc).__name__}: {exc}"
            (out_dir / f"modeling_dataset_v2_{month}.csv").unlink(missing_ok=True)
            print(f"[BLOCK] {month}: {reason}")
            month_records[month] = {
                **entry, "status": "BLOCK", "reason": reason,
                "rows": None, "exposure": None, "events": None, "zero_row_share": None,
            }
            continue
        entry.update(month_snapshot(monthly))
        month_records[month] = entry
        built_months.append(month)
        print(
            f"[build] {month}: {entry['rows']:,} rows, exposure {entry['exposure']:,}, "
            f"events {entry['events']:,}, zero {entry['zero_row_share']:.3%}"
        )

    july_equal = False
    july_full = None
    locked_hash = None
    if JULY in built_months:
        locked_path = repo / LOCKED_JULY_REL
        if not locked_path.exists():
            raise SystemExit(f"Locked July V2 table missing: {locked_path}")
        rebuilt = pd.read_csv(out_dir / f"modeling_dataset_v2_{JULY}.csv", dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
        locked = pd.read_csv(locked_path, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
        july_equal, failures = july_matches_locked(rebuilt, locked)
        if not july_equal:
            raise SystemExit("Rebuilt July does not match the locked V2 table:\n- " + "\n- ".join(failures))
        july_full = july_full_frame_equal(rebuilt, locked)
        locked_hash = rebuild.sha256_file(locked_path)
        print(
            f"[check] rebuilt July equals the locked table on rows/exposure/events "
            f"(full-frame identical: {july_full}); locked sha256 {locked_hash[:12]}..."
        )

    stacked = None
    if built_months:
        stacked = stack_months(out_dir, built_months)
        stacked_path = out_dir / STACKED_NAME
        stacked.to_csv(stacked_path, index=False)
        print(f"[stack] {len(stacked):,} rows -> {stacked_path}")

    payload = build_manifest_payload(report, month_records, months, july_equal, july_full, locked_hash)
    manifest_path = repo / MANIFEST_REL
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(
        f"[manifest] {manifest_path} "
        f"({payload['totals']['months_built']} built, {payload['totals']['months_blocked']} blocked)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
