#!/usr/bin/env python3
"""Reproduce H2 with freshness-checked July-2025 ANS CONS sources.

Fresh run:
    pixi run reproduce-h2

Cached-source run (requires existing CONS freshness sidecars):
    pixi run reproduce-h2-cached

The fresh path executes notebook 1 so all eleven states' historical CONS archives are checked
against the current ANS HTTP validators before notebook 2 recomputes `region_comparison_202507.csv`.
Notebook 5 is then re-executed and the static H2 narrative in notebooks/documentation is synchronized
from the resulting comparison table.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

NORTH_STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
OTHER_STATES = ["BA", "GO", "MG", "RS"]
ALL_STATES = NORTH_STATES + OTHER_STATES
REFERENCE_MONTH = "202507"
MIN_CONS_REVISION_DATE = date(2026, 8, 20)


def run_notebook(repo: Path, relative_path: str) -> None:
    print(f"\n=== Executing {relative_path} ===")
    subprocess.run(
        [
            "jupyter",
            "nbconvert",
            "--to", "notebook",
            "--execute",
            "--inplace",
            relative_path,
            "--ExecutePreprocessor.timeout=-1",
        ],
        cwd=repo,
        check=True,
    )


def verify_cons_freshness(repo: Path) -> None:
    base = repo / "data/raw/ans/tiss/ambulatorial/extracted"
    for uf in ALL_STATES:
        folder = base / f"{uf}_CONS"
        archive = f"{uf}_{REFERENCE_MONTH}_AMB_CONS.zip"
        expected_csv = f"{uf}_{REFERENCE_MONTH}_AMB_CONS.csv"
        metadata_path = folder / f".{archive}.source.json"
        csv_path = folder / expected_csv
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing {uf} CONS CSV: {csv_path}")
        if not metadata_path.exists():
            raise FileNotFoundError(
                f"Missing freshness metadata for {uf}: {metadata_path}. "
                "Run the fresh reproduction path, not --skip-download."
            )
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        last_modified = metadata.get("remote_validators", {}).get("last_modified")
        if not last_modified:
            raise AssertionError(f"{uf} CONS metadata has no Last-Modified validator")
        source_date = parsedate_to_datetime(last_modified).date()
        if source_date < MIN_CONS_REVISION_DATE:
            raise AssertionError(
                f"{uf} CONS is pre-revision: {last_modified}; expected 2026-08-20 or newer"
            )
        if expected_csv not in metadata.get("expected_files", []):
            raise AssertionError(f"{uf} CONS metadata does not name {expected_csv}")
    print("[PASS] all 11 CONS sources are tracked at the 2026-08-20 revision or newer")


def verify_outputs(repo: Path) -> None:
    comparison = repo / "data/interim/region_comparison_202507.csv"
    artifact = repo / "assets/hypotheses/h2_region_comparison_202507.json"
    figure = repo / "assets/hypotheses/02_claims_vs_incidence_gap_h2.png"
    for path in [comparison, artifact, figure]:
        if not path.exists():
            raise FileNotFoundError(f"Expected H2 output missing: {path}")

    payload = json.loads(artifact.read_text(encoding="utf-8"))
    states = [row["uf"] for row in payload["state_rates"]]
    if states != ALL_STATES:
        raise AssertionError(f"Unexpected H2 scope/order: {states} != {ALL_STATES}")
    h2 = payload["h2"]
    print("[PASS] region comparison, H2 figure and provenance artifact were regenerated")
    print(
        "H2: "
        f"claims_gap={h2['claims_gap']:.4f}x, "
        f"chi2={h2['chi2']:.2f}, "
        f"Cramer's V={h2['cramers_v']:.4f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Reuse local raw files, but still require freshness sidecars for all 11 CONS sources.",
    )
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]

    if not args.skip_download:
        run_notebook(repo, "notebooks/1_data_download.ipynb")
    verify_cons_freshness(repo)

    run_notebook(repo, "notebooks/2_data_pipeline.ipynb")
    run_notebook(repo, "notebooks/5_hypotheses.ipynb")

    print("\n=== Synchronizing H2 narrative ===")
    subprocess.run(
        [sys.executable, str(repo / "scripts/sync_h2_region_comparison_202507.py"), "--write"],
        cwd=repo,
        check=True,
    )
    verify_cons_freshness(repo)
    verify_outputs(repo)
    print("\nH2 reproduction complete. Review git diff before committing generated notebooks/assets/docs.")


if __name__ == "__main__":
    main()
