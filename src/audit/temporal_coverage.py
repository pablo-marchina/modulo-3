#!/usr/bin/env python3
"""Temporal coverage audit for the Artifact 7 dataset.

Answers one question from the data itself: how many distinct periods does the
project actually cover, and what may therefore be claimed about time.

The audit reads the analysis-ready tables under data/interim/ and reports the
distinct periods it finds, the event volume in each, and a verdict on which
class of temporal statement the evidence supports. It writes nothing and
changes nothing.

Usage
    python3 src/audit/temporal_coverage.py
    python3 src/audit/temporal_coverage.py --repo /content/g03

When the interim tables have not been generated yet, the audit falls back to
the pipeline configuration and reports the period the pipeline is pinned to,
saying plainly that the count comes from configuration rather than from data.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

# Columns that may carry a period or an event date, in order of preference.
PERIOD_COLUMNS = ["ID_CMPT_MOVEL", "COMPETENCIA", "competencia", "REFERENCE_MONTH"]
DATE_COLUMNS = ["DT_REALIZACAO", "DT_EVENTO", "DATA_REALIZACAO"]

# Tables the audit inspects, if present.
CANDIDATE_TABLES = [
    "breast_cancer_north_*.csv",
    "beneficiary_exposure_north_*.csv",
    "beneficiary_links_north_*.csv",
]

# Verdicts, from weakest to strongest evidence.
VERDICT_NONE = (
    "No temporal claim is available. The data covers a single period, so it "
    "cannot show variation across periods of any kind."
)
VERDICT_INTRA = (
    "Only intra-period variation is available. Event dates vary inside one "
    "period, which supports statements about distribution within that period "
    "and never about seasonality."
)
VERDICT_ACROSS = (
    "Variation across periods is available. With this many periods the data "
    "supports a statement about differences between them, but a seasonal cycle "
    "requires at least one full year of coverage."
)
VERDICT_SEASONAL = (
    "Seasonality is available for analysis: the coverage spans at least twelve "
    "periods, so a within-year cycle can be examined."
)


def find_interim(repo: Path) -> Path | None:
    for candidate in (repo / "data" / "interim", repo.parent / "data" / "interim"):
        if candidate.exists():
            return candidate
    return None


def pinned_period_from_pipeline(repo: Path) -> list[str]:
    """Read the period the pipeline is pinned to, from the notebook source."""
    found = []
    for name in ("1_data_download.ipynb", "2_data_pipeline.ipynb"):
        path = repo / "notebooks" / name
        if not path.exists():
            continue
        try:
            nb = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        source = "\n".join(
            "".join(cell.get("source", [])) for cell in nb.get("cells", [])
        )
        for match in re.finditer(r'REFERENCE_MONTH\s*=\s*["\'](\d{6})["\']', source):
            found.append(match.group(1))
    return sorted(set(found))


def read_periods(table: Path) -> tuple[list[str], Counter, str | None]:
    """Return (period values, per-period counts, the column they came from)."""
    with table.open(newline="", encoding="utf-8", errors="ignore") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            return [], Counter(), None

        column = next((c for c in PERIOD_COLUMNS if c in header), None)
        if column is None:
            date_column = next((c for c in DATE_COLUMNS if c in header), None)
            if date_column is None:
                return [], Counter(), None
            index = header.index(date_column)
            counts = Counter()
            for row in reader:
                if index < len(row) and len(row[index]) >= 7:
                    counts[row[index][:7]] += 1  # YYYY-MM
            return sorted(counts), counts, f"{date_column} (truncated to month)"

        index = header.index(column)
        counts = Counter()
        for row in reader:
            if index < len(row) and row[index]:
                counts[row[index]] += 1
        return sorted(counts), counts, column


def read_date_spread(table: Path) -> tuple[str, str, int] | None:
    """Earliest date, latest date and distinct day count inside the table."""
    with table.open(newline="", encoding="utf-8", errors="ignore") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            return None
        column = next((c for c in DATE_COLUMNS if c in header), None)
        if column is None:
            return None
        index = header.index(column)
        days = set()
        for row in reader:
            if index < len(row) and len(row[index]) >= 10:
                days.add(row[index][:10])
        if not days:
            return None
        return min(days), max(days), len(days)


def verdict_for(period_count: int, distinct_days: int) -> str:
    if period_count >= 12:
        return VERDICT_SEASONAL
    if period_count > 1:
        return VERDICT_ACROSS
    if distinct_days > 1:
        return VERDICT_INTRA
    return VERDICT_NONE


def main() -> int:
    parser = argparse.ArgumentParser(description="Temporal coverage audit")
    parser.add_argument("--repo", default=".", help="repository root")
    args = parser.parse_args()
    repo = Path(args.repo).resolve()

    print("Temporal coverage audit")
    print(f"repository: {repo}")
    print()

    interim = find_interim(repo)
    periods: set[str] = set()
    distinct_days = 0
    inspected = 0

    if interim is None:
        print("data/interim/ not found, so no table could be inspected.")
        print("Falling back to the pipeline configuration.")
        print()
        pinned = pinned_period_from_pipeline(repo)
        if pinned:
            for value in pinned:
                print(f"  pipeline pinned to REFERENCE_MONTH = {value}")
            periods = set(pinned)
        else:
            print("  no REFERENCE_MONTH found in the download or pipeline notebook")
            print("\nInconclusive: generate the interim tables and run again.")
            return 1
        source_note = "pipeline configuration (data not generated in this checkout)"
    else:
        for pattern in CANDIDATE_TABLES:
            for table in sorted(interim.glob(pattern)):
                inspected += 1
                values, counts, column = read_periods(table)
                print(f"  {table.name}")
                if column is None:
                    print("      no period or date column found")
                    continue
                print(f"      period column: {column}")
                for value in values:
                    print(f"      {value}: {counts[value]:,} rows")
                periods.update(values)
                spread = read_date_spread(table)
                if spread:
                    first, last, day_count = spread
                    distinct_days = max(distinct_days, day_count)
                    print(f"      event dates: {first} to {last} ({day_count} distinct days)")
        if inspected == 0:
            print("  no analysis-ready table matched the expected names.")
            return 1
        source_note = f"{inspected} analysis-ready table(s)"
        print()

    print(f"Distinct periods found: {len(periods)}  ({', '.join(sorted(periods))})")
    print(f"Evidence source: {source_note}")
    if distinct_days:
        print(f"Distinct event days inside the covered period: {distinct_days}")
    print()
    print("Verdict")
    print("-------")
    for line in verdict_for(len(periods), distinct_days).split(". "):
        if line:
            print(f"  {line.rstrip('.')}.")
    print()
    print("Wording constraints follow from this verdict; see")
    print("documents/extras/temporal_coverage_audit.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
