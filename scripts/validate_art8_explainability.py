#!/usr/bin/env python3
"""Validate the committed Artifact 8 final-model explainability report (#180).

This script is intentionally data-free: it reads only committed (or working-tree)
artifacts, never `data/`. It checks that the report's numbers are the ones the
generator wrote and the lock froze:

- the report names the selected model `stratified_rate_benchmark`;
- every table in `explainability_final.md` equals its source in
  `explainability_final_202507.json` (run facts, single-factor effects, service
  summary, out-of-time errors) up to the report's own rounding;
- the JSON `out_of_time_errors` and `challenger_out_of_time_errors` are exactly
  the matching filter of `out_of_time_lock_2025.json` `results`, including the
  `lock:results[i]` pointers;
- the raw lock rows the two error figures plot equal the extracted error entries,
  so the figures cannot drift from the numbers the report quotes;
- the reused Artifact 7 block equals `feature_importance.md`,
  `explainability_feature_review.md` and `feature_ablation_summary.md`;
- the four new figures are referenced by the report and exist on disk.

The lock is not carried by this merge request, so this reads the official one
from the working tree. On a clean checkout the check fails with a clear message
naming the merge request that produces it (see `LOCK_PROVENANCE`).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPORT_PATH = Path("assets/final_model/explainability_final.md")
EXPLAINABILITY_JSON_PATH = Path("assets/final_model/explainability_final_202507.json")
LOCK_PATH = Path("assets/final_model/out_of_time_lock_2025.json")
ART7_RESULTS = Path("assets/model_comparison/results")

# The official lock is produced by the single authorized out-of-time run in merge request !191;
# this merge request deliberately does not carry it, so the verifier reads it from the working tree.
LOCK_PROVENANCE = (
    "the official out-of-time lock from the single authorized run in merge request !191"
)

# Basenames the report must reference; resolved relative to the report's own directory.
NEW_FIGURES = (
    "explainability_final_attribute_effects_202507.png",
    "explainability_final_rate_by_service_202507.png",
    "explainability_final_error_by_month_2025.png",
    "explainability_final_error_by_service_2025.png",
)
ART7_FIGURES = (
    "explainability_feature_importance.png",
    "partner_review_feature_ablation.png",
)

# Rounding tolerance per column: a 4-decimal cell is within 5e-5, a 3-decimal
# cell within 5e-4, a 2-decimal cell within 5e-3, of the JSON value.
TOL_4DP = 5e-5
TOL_3DP = 5e-4
TOL_2DP = 5e-3


def _table_blocks(text: str) -> list[list[str]]:
    blocks, current = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|"):
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def read_md_tables(path: Path) -> list[dict[str, str]]:
    """Every Markdown table in `path` as a list of header -> cell dictionaries."""
    tables = []
    for block in _table_blocks(path.read_text(encoding="utf-8")):
        header = [cell.strip() for cell in block[0].strip("|").split("|")]
        if len(block) < 3 or not _is_separator(
            [cell.strip() for cell in block[1].strip("|").split("|")]
        ):
            raise ValueError(
                f"{path}: a pipe block is not a header/separator/data table"
            )
        rows = []
        for line in block[2:]:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) != len(header):
                raise ValueError(
                    f"{path}: row {line!r} has {len(cells)} cells, header has {len(header)}"
                )
            rows.append(dict(zip(header, cells)))
        tables.append(rows)
    return tables


def find_table(
    tables: list[dict[str, str]], columns: tuple[str, ...]
) -> dict[str, str]:
    """The single table whose header contains every column in `columns`."""
    matches = [table for table in tables if set(columns) <= set(table[0])]
    if len(matches) != 1:
        raise AssertionError(
            f"expected exactly one table with columns {columns}, found {len(matches)}"
        )
    return matches[0]


def _num(row: dict[str, str], column: str) -> float:
    return float(row[column])


def _close(report: float, source: float, tolerance: float, context: str) -> None:
    if abs(report - source) > tolerance:
        raise AssertionError(f"{context}: report {report!r} != source {source!r}")


def _int(report: dict[str, str], column: str, source: int, context: str) -> None:
    if int(float(report[column])) != source:
        raise AssertionError(
            f"{context}: report {report[column]!r} != source {source!r}"
        )


def check_report_numbers(report_tables: list[dict[str, str]], payload: dict) -> int:
    """The report's four data tables against the generator's JSON. Returns rows checked."""
    checked = 0

    facts = find_table(report_tables, ("quantity", "value"))
    by_quantity = {row["quantity"]: row["value"] for row in facts}
    fitted = payload["fitted_rate_table"]
    source = fitted["source"]
    _int({"v": by_quantity["fitted strata"]}, "v", int(fitted["n_strata"]), "run facts")
    _close(
        float(by_quantity["fallback rate /1,000"]),
        float(fitted["fallback_rate_per_1000"]),
        TOL_4DP,
        "run facts",
    )
    _int(
        {"v": by_quantity["July development rows"]},
        "v",
        int(source["rows"]),
        "run facts",
    )
    _int(
        {"v": by_quantity["development municipalities"]},
        "v",
        int(source["municipalities"]),
        "run facts",
    )
    _int(
        {"v": by_quantity["total exposure (beneficiary links)"]},
        "v",
        int(source["beneficiary_links"]),
        "run facts",
    )
    _int(
        {"v": by_quantity["exposure weight sum (5 services)"]},
        "v",
        int(source["exposure_weight_sum"]),
        "run facts",
    )
    _close(
        float(by_quantity["baseline rate /1,000"]),
        float(payload["attribute_effects"]["baseline_rate_per_1000"]),
        TOL_4DP,
        "run facts",
    )
    if by_quantity["fit source sha256 (lf)"].strip("`") != source["sha256_lf"]:
        raise AssertionError("run facts: fit source sha256 does not match the JSON")
    if (
        by_quantity["fit hash matches lock"].strip().lower()
        != str(bool(fitted["matches_lock_source_hash"])).lower()
    ):
        raise AssertionError(
            "run facts: matches_lock_source_hash does not match the JSON"
        )
    checked += len(facts)

    effects = find_table(
        report_tables,
        (
            "attribute",
            "level",
            "standardized rate /1,000",
            "shift vs baseline",
            "ratio to baseline",
            "strata present",
            "renormalized exposure",
        ),
    )
    json_effects = payload["attribute_effects"]["factors"]
    seen: set[tuple[str, str]] = set()
    for row in effects:
        factor, level = row["attribute"], row["level"]
        if factor not in json_effects:
            raise AssertionError(f"attribute effects: unknown factor {factor!r}")
        record = next(
            (
                entry
                for entry in json_effects[factor]["levels"]
                if entry["level"] == level
            ),
            None,
        )
        if record is None:
            raise AssertionError(f"attribute effects: unknown level {factor}={level!r}")
        seen.add((factor, level))
        context = f"attribute effects {factor}={level}"
        _close(
            _num(row, "standardized rate /1,000"),
            record["effect_rate_per_1000"],
            TOL_4DP,
            context,
        )
        _close(_num(row, "shift vs baseline"), record["shift"], TOL_4DP, context)
        _close(_num(row, "ratio to baseline"), record["ratio"], TOL_3DP, context)
        _int(row, "strata present", int(record["n_strata_present"]), context)
        _int(
            row, "renormalized exposure", int(record["renormalized_exposure"]), context
        )
    expected_levels = {
        (factor, entry["level"])
        for factor, block in json_effects.items()
        for entry in block["levels"]
    }
    if seen != expected_levels:
        raise AssertionError(
            f"attribute effects: report covers {len(seen)} levels, JSON has {len(expected_levels)}"
        )
    checked += len(effects)

    services = find_table(
        report_tables,
        (
            "service",
            "observed rate /1,000",
            "standardized rate /1,000",
            "standardized shift",
            "standardized ratio",
            "rows",
            "exposure",
            "strata",
        ),
    )
    json_services = {
        entry["service"]: entry for entry in payload["service_rate_summary"]
    }
    for row in services:
        service = row["service"]
        if service not in json_services:
            raise AssertionError(f"service summary: unknown service {service!r}")
        record = json_services[service]
        context = f"service summary {service}"
        _close(
            _num(row, "observed rate /1,000"),
            record["observed_rate_per_1000"],
            TOL_4DP,
            context,
        )
        _close(
            _num(row, "standardized rate /1,000"),
            record["standardized_rate_per_1000"],
            TOL_4DP,
            context,
        )
        _close(
            _num(row, "standardized shift"),
            record["standardized_shift"],
            TOL_4DP,
            context,
        )
        _close(
            _num(row, "standardized ratio"),
            record["standardized_ratio"],
            TOL_3DP,
            context,
        )
        _int(row, "rows", int(record["n_rows"]), context)
        _int(row, "exposure", int(record["exposure"]), context)
        _int(row, "strata", int(record["n_strata"]), context)
    if set(json_services) != {row["service"] for row in services}:
        raise AssertionError("service summary: services in the report and JSON differ")
    checked += len(services)

    error_months = find_table(
        report_tables,
        (
            "month",
            "all-services exposure_weighted_mae",
            "all-services event_count_mae",
        ),
    )
    entries = payload["out_of_time_errors"]["entries"]
    month_of = {
        ("pooled" if month == "pooled" else f"{month[:4]}-{month[4:]}"): month
        for month in payload["out_of_time_errors"]["months"]
    }
    by_month_all = {
        (entry["month"], entry["metric"]): entry["value"]
        for entry in entries
        if entry["service"] == "all"
    }
    for row in error_months:
        label = row["month"]
        if label not in month_of:
            raise AssertionError(f"error by month: unknown month {label!r}")
        month = month_of[label]
        context = f"error by month {label}"
        _close(
            _num(row, "all-services exposure_weighted_mae"),
            by_month_all[(month, "exposure_weighted_mae")],
            TOL_4DP,
            context,
        )
        _close(
            _num(row, "all-services event_count_mae"),
            by_month_all[(month, "event_count_mae")],
            TOL_4DP,
            context,
        )
    if set(month_of) != {row["month"] for row in error_months}:
        raise AssertionError("error by month: months in the report and JSON differ")
    checked += len(error_months)

    error_services = find_table(
        report_tables,
        ("service", "pooled exposure_weighted_mae", "pooled event_count_mae"),
    )
    for row in error_services:
        service = row["service"]
        context = f"error by service {service}"
        primary = next(
            (
                entry
                for entry in entries
                if entry["month"] == "pooled"
                and entry["service"] == service
                and entry["metric"] == "exposure_weighted_mae"
            ),
            None,
        )
        secondary = next(
            (
                entry
                for entry in entries
                if entry["month"] == "pooled"
                and entry["service"] == service
                and entry["metric"] == "event_count_mae"
            ),
            None,
        )
        if primary is None or secondary is None:
            raise AssertionError(f"{context}: no pooled JSON entry")
        _close(
            _num(row, "pooled exposure_weighted_mae"),
            primary["value"],
            TOL_4DP,
            context,
        )
        _close(
            _num(row, "pooled event_count_mae"), secondary["value"], TOL_4DP, context
        )
    checked += len(error_services)
    return checked


def check_decision_numbers(report_text: str, payload: dict) -> int:
    """The selection numbers quoted in the report prose against `decision_summary`."""
    summary = payload["decision_summary"]
    best = summary["challengers"][summary["best_challenger"]]
    quoted = {
        "reference pooled": f"{summary['reference_pooled']:.4f}",
        "margin": f"{summary['margin']:.4f}",
        "best challenger pooled": f"{best['pooled']:.4f}",
    }
    for name, value in quoted.items():
        if value not in report_text:
            raise AssertionError(f"decision summary: report omits {name} {value!r}")
    required = summary["required_wins"]
    months = summary["n_months"]
    if f"{required} of {months}" not in report_text:
        raise AssertionError(
            f"decision summary: report omits the required {required} of {months} months"
        )
    if f"{best['months_won']} of {months}" not in report_text:
        raise AssertionError(
            f"decision summary: report omits the challenger's {best['months_won']} of {months} months"
        )
    estimator = summary.get("best_challenger_estimator")
    if estimator and estimator not in report_text:
        raise AssertionError(
            f"decision summary: report omits the best challenger's estimator {estimator!r}"
        )
    for name, record in summary["challengers"].items():
        if record["qualifies"]:
            raise AssertionError(
                f"decision summary: challenger {name!r} qualifies, but the report claims none does"
            )
    return len(quoted)


def check_lock_block(payload: dict, lock: dict, block_key: str) -> int:
    """One error block must be the lock's frozen filter, pointers included."""
    block = payload[block_key]
    candidate, population = block["candidate"], block["population"]
    months, services, metrics = block["months"], block["services"], block["metrics"]

    locked = {}
    for index, row in enumerate(lock["results"]):
        key = (row["month"], row["service"], row["metric"])
        if (
            row["candidate"] == candidate
            and row["population"] == population
            and row["month"] in months
            and row["service"] in services
            and row["metric"] in metrics
        ):
            locked[key] = (float(row["value"]), index)

    expected = [
        (month, service, metric)
        for month in months
        for service in services
        for metric in metrics
    ]
    if len(locked) != len(expected):
        raise AssertionError(
            f"{block_key}: expected {len(expected)} frozen {candidate} rows, found {len(locked)}"
        )

    entries = block["entries"]
    if len(entries) != len(expected):
        raise AssertionError(
            f"{block_key}: expected {len(expected)} error entries, found {len(entries)}"
        )
    for entry, key in zip(entries, expected):
        if (entry["month"], entry["service"], entry["metric"]) != key:
            raise AssertionError(
                f"{block_key}: entry out of order at {key}, got "
                f"{entry['month']}/{entry['service']}/{entry['metric']}"
            )
        value, index = locked[key]
        if abs(entry["value"] - value) > 1e-12:
            raise AssertionError(
                f"{block_key}: {key} value {entry['value']} != lock {value}"
            )
        expected_source = f"lock:results[{index}]"
        if entry["source"] != expected_source:
            raise AssertionError(
                f"{block_key}: {key} source {entry['source']!r} != {expected_source!r}"
            )
    return len(entries)


def check_lock_agreement(payload: dict, lock: dict) -> int:
    """Both error blocks (selected model and best challenger) must match the lock's frozen filter."""
    return sum(
        check_lock_block(payload, lock, key)
        for key in ("out_of_time_errors", "challenger_out_of_time_errors")
    )


def check_error_figure_inputs(payload: dict, lock: dict) -> int:
    """The raw lock rows the two error figures plot must equal the extracted JSON entries.

    `plot_error_by_month` reads the lock's primary metric for `population="all"`, `service="all"`
    across the test months, and `plot_error_by_service` reads the pooled per-service rows.
    Reproducing those filters and comparing to each block's `entries` proves the figures cannot plot
    numbers the report does not quote.
    """
    checked = 0
    for block_key in ("out_of_time_errors", "challenger_out_of_time_errors"):
        block = payload[block_key]
        candidate = block["candidate"]
        primary = block["metrics"][0]
        entries = {
            (entry["month"], entry["service"]): entry["value"]
            for entry in block["entries"]
            if entry["metric"] == primary
        }
        # Figure 3: one point per test month, all services.
        monthly = {
            row["month"]: float(row["value"])
            for row in lock["results"]
            if row["candidate"] == candidate
            and row["population"] == block["population"]
            and row["metric"] == primary
            and row["service"] == "all"
            and row["month"] != "pooled"
            and row["month"] in block["months"]
        }
        for month, value in monthly.items():
            if abs(entries[(month, "all")] - value) > 1e-12:
                raise AssertionError(
                    f"{block_key}: figure input {month}/all {value} != json "
                    f"{entries[(month, 'all')]}"
                )
            checked += 1
        # Figure 4: one bar per service, pooled over the months.
        per_service = {
            row["service"]: float(row["value"])
            for row in lock["results"]
            if row["candidate"] == candidate
            and row["population"] == block["population"]
            and row["metric"] == primary
            and row["month"] == "pooled"
            and row["service"] in block["services"]
            and row["service"] != "all"
        }
        for service, value in per_service.items():
            if abs(entries[("pooled", service)] - value) > 1e-12:
                raise AssertionError(
                    f"{block_key}: figure input pooled/{service} {value} != json "
                    f"{entries[('pooled', service)]}"
                )
            checked += 1
    return checked


def check_reused_block(report_tables: list[dict[str, str]], results_dir: Path) -> int:
    """The reused Artifact 7 table against the three committed Artifact 7 files."""
    reused = find_table(
        report_tables,
        (
            "attribute",
            "impurity mean",
            "permutation mean",
            "impurity rank",
            "permutation rank",
            "ablation rank min",
            "ablation rank max",
            "mean MAE rise %",
        ),
    )
    importance = find_table(
        read_md_tables(results_dir / "feature_importance.md"),
        (
            "attribute",
            "impurity_mean",
            "permutation_mean",
            "impurity_rank",
            "permutation_rank",
        ),
    )
    review = find_table(
        read_md_tables(results_dir / "explainability_feature_review.md"),
        ("attribute", "ablation_rank_min", "ablation_rank_max"),
    )
    ablation = find_table(
        read_md_tables(results_dir / "feature_ablation_summary.md"),
        ("model", "dropped_group", "pct_change_mae"),
    )

    importance_by = {row["attribute"]: row for row in importance}
    review_by = {row["attribute"]: row for row in review}
    rise_by: dict[str, list[float]] = {}
    for row in ablation:
        rise_by.setdefault(row["dropped_group"], []).append(
            float(row["pct_change_mae"])
        )

    for row in reused:
        attribute = row["attribute"]
        if attribute not in importance_by or attribute not in review_by:
            raise AssertionError(f"reused block: unknown attribute {attribute!r}")
        context = f"reused block {attribute}"
        imp, rev = importance_by[attribute], review_by[attribute]
        _close(
            _num(row, "impurity mean"), float(imp["impurity_mean"]), TOL_4DP, context
        )
        _close(
            _num(row, "permutation mean"),
            float(imp["permutation_mean"]),
            TOL_4DP,
            context,
        )
        _int(row, "impurity rank", int(float(imp["impurity_rank"])), context)
        _int(row, "permutation rank", int(float(imp["permutation_rank"])), context)
        _int(row, "ablation rank min", int(float(rev["ablation_rank_min"])), context)
        _int(row, "ablation rank max", int(float(rev["ablation_rank_max"])), context)
        if attribute not in rise_by:
            raise AssertionError(f"{context}: no ablation rows for the attribute")
        _close(
            _num(row, "mean MAE rise %"),
            sum(rise_by[attribute]) / len(rise_by[attribute]),
            TOL_2DP,
            context,
        )
    if set(review_by) != {row["attribute"] for row in reused}:
        raise AssertionError(
            "reused block: attributes in the report and review file differ"
        )
    return len(reused)


def check_figures(report_path: Path) -> int:
    """The four new figures (and the two reused Artifact 7 figures) are linked and present."""
    text = report_path.read_text(encoding="utf-8")
    links = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
    resolved = [report_path.parent / link for link in links]
    basenames = {path.name for path in resolved}

    for name in NEW_FIGURES:
        if name not in basenames:
            raise AssertionError(f"the report does not reference the new figure {name}")
        path = report_path.parent / "figures" / name
        if not path.is_file():
            raise AssertionError(f"the new figure {path} is missing")
    for name in ART7_FIGURES:
        if name not in basenames:
            raise AssertionError(
                f"the report does not reference the Artifact 7 figure {name}"
            )
        path = report_path.parent / ".." / "model_comparison" / "figures" / name
        if not (path.resolve()).is_file():
            raise AssertionError(f"the Artifact 7 figure {path} is missing")
    return len(links)


def validate(repo: Path) -> None:
    report_path = repo / REPORT_PATH
    json_path = repo / EXPLAINABILITY_JSON_PATH
    lock_path = repo / LOCK_PATH
    results_dir = repo / ART7_RESULTS

    for path in (report_path, json_path):
        if not path.is_file():
            raise SystemExit(
                f"{path} is missing; run `pixi run explain-final-model` first"
            )
    if not lock_path.is_file():
        raise SystemExit(
            f"The out-of-time lock is missing ({LOCK_PATH}); {LOCK_PROVENANCE} cannot be checked "
            "against. This merge request does not carry the lock, so a clean checkout fails until "
            "!191 is merged (or this branch is rebased onto it). To run the check locally, place "
            "that official lock at the path above; do not regenerate a duplicate."
        )

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    report_text = report_path.read_text(encoding="utf-8")

    if payload["explained_model"]["selected"] != "stratified_rate_benchmark":
        raise AssertionError("the JSON does not explain stratified_rate_benchmark")
    if "stratified_rate_benchmark" not in report_text:
        raise AssertionError("the report does not name stratified_rate_benchmark")

    report_tables = read_md_tables(report_path)
    numbers = check_report_numbers(report_tables, payload)
    decision = check_decision_numbers(report_text, payload)
    locked = check_lock_agreement(payload, lock)
    figure_inputs = check_error_figure_inputs(payload, lock)
    reused = check_reused_block(report_tables, results_dir)
    figures = check_figures(report_path)

    print("Artifact 8 explainability report validated.")
    print(f"  selected model : {payload['explained_model']['selected']}")
    print(
        f"  baseline       : {payload['attribute_effects']['baseline_rate_per_1000']:.4f} per 1,000"
    )
    print(f"  table cells    : {numbers} report values match the JSON")
    print(f"  decision       : {decision} selection numbers match decision_summary")
    print(f"  frozen errors  : {locked} JSON rows match the lock filter and pointers")
    print(
        f"  figure inputs  : {figure_inputs} raw-lock rows match the extracted error entries"
    )
    print(f"  reused ART 7   : {reused} attributes match the three Artifact 7 files")
    print(f"  figures        : {figures} links; 4 new + 2 reused figures present")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."), help="repository root")
    args = parser.parse_args()
    try:
        validate(args.repo.resolve())
    except AssertionError as exc:
        print(f"validation failed: {exc}", file=__import__("sys").stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
