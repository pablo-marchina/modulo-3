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
    "No temporal claim is available. The data covers a single period at a "
    "single granularity, so it can show no variation over time of any kind."
)
VERDICT_INTRA = (
    "Only intra-period variation is available. The event field resolves finer "
    "than the reference period, which supports statements about distribution "
    "inside that period and never about seasonality."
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


def read_date_granularity(table: Path):
    """What the event-date field actually resolves to, read from the values.

    The column name suggests a date, but the stored value decides. A value of
    "2025-07" carries no day, so nothing inside the month can be distributed.
    Returns (granularity, distinct values, earliest, latest) or None.
    """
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
        values, lengths = set(), Counter()
        for row in reader:
            if index < len(row) and row[index]:
                values.add(row[index])
                lengths[len(row[index])] += 1
        if not values:
            return None
        width = lengths.most_common(1)[0][0]
        if width >= 10:
            granularity = "day"
        elif width >= 7:
            granularity = "month"
        elif width >= 4:
            granularity = "year"
        else:
            granularity = "unknown"
        return granularity, len(values), min(values), max(values)


def verdict_for(period_count: int, sub_period_values: int) -> str:
    if period_count >= 12:
        return VERDICT_SEASONAL
    if period_count > 1:
        return VERDICT_ACROSS
    if sub_period_values > 1:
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
    sub_period_values = 0
    granularity_note = None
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
                detail = read_date_granularity(table)
                if detail:
                    granularity, distinct, first, last = detail
                    if granularity != "day":
                        sub = 1  # nothing finer than the period is available
                    else:
                        sub = distinct
                    sub_period_values = max(sub_period_values, sub)
                    granularity_note = granularity
                    print(
                        f"      event field resolves to: {granularity} "
                        f"({distinct} distinct values, {first} to {last})"
                    )
        if inspected == 0:
            print("  no analysis-ready table matched the expected names.")
            return 1
        source_note = f"{inspected} analysis-ready table(s)"
        print()

    print(f"Distinct periods found: {len(periods)}  ({', '.join(sorted(periods))})")
    print(f"Evidence source: {source_note}")
    if granularity_note:
        print(f"Event-date granularity found in the data: {granularity_note}")
    print()
    print("Verdict")
    print("-------")
    for line in verdict_for(len(periods), sub_period_values).split(". "):
        if line:
            print(f"  {line.rstrip('.')}.")
    print()
    print("Wording constraints follow from this verdict; see")
    print("documents/extras/temporal_coverage_audit.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
