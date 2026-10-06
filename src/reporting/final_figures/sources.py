"""Load and validate the six committed result files the final figures are plotted from (#182).

Nothing here computes a result. It reads the frozen files, parses the two markdown tables in
the overfitting report with a small table parser, parses the five JSON result files, and
exposes each parsed structure beside the raw text and the path of its source file so captions
can be worded from the file itself. Missing or drifted files raise with the file named.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

# The six result files, keyed by a stable logical name. One file per chart category, except
# the overfitting report which holds the two tables category 2 reads.
SOURCE_PATHS: dict[str, str] = {
    "out_of_time_lock": "assets/final_model/out_of_time_lock_2025.json",
    "overfitting_diagnostics": "assets/final_model/overfitting_diagnostics_202507.md",
    "metrics_by_service": "assets/final_model/metrics_by_service_202507.json",
    "seasonality": "assets/final_model/seasonality_2025.json",
    "municipality_segmentation": "assets/final_model/municipality_segmentation_202507.json",
    "uncertainty": "assets/final_model/uncertainty_202507.json",
}

# The `artifact` field each JSON must carry, checked so a swapped or stale file is caught.
_EXPECTED_ARTIFACTS: dict[str, str] = {
    "out_of_time_lock": "out_of_time_lock",
    "metrics_by_service": "metrics_by_service",
    "seasonality": "seasonality_2025",
    "municipality_segmentation": "municipality_segmentation",
    "uncertainty": "prediction_dispersion_ranges",
}

# Section heading, source column names and the snake_case keys the parsed rows expose.
_GAP_SECTION = "1. Train vs validation gap per fold"
_GAP_COLUMNS = ("candidate", "train MAE", "validation MAE", "gap", "min gap", "max gap")
_GAP_KEYS = ("candidate", "train_mae", "validation_mae", "gap", "min_gap", "max_gap")

_LEARNING_SECTION = "3. Learning curve by number of training municipalities"
_LEARNING_COLUMNS = ("candidate", "10%", "25%", "50%", "75%", "100%")
_LEARNING_KEYS = ("candidate", "pct_10", "pct_25", "pct_50", "pct_75", "pct_100")

_DECISION_KEYS = ("reference", "margin", "months", "reference_pooled", "challengers")


@dataclass(frozen=True)
class Sources:
    """The six parsed result structures plus the raw text and path of each source file.

    paths / raw_text are keyed by the six logical names in `SOURCE_PATHS`.
    """

    repo_root: Path
    paths: dict[str, str]
    raw_text: dict[str, str]
    out_of_time_lock: dict
    gap_by_fold: list[dict]
    learning_curve: list[dict]
    metrics_by_service: dict
    seasonality: dict
    municipality_segmentation: dict
    uncertainty: dict


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_separator(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and set(stripped) <= set("|-: ")


def _parse_tables(text: str) -> dict[str, list[dict[str, str]]]:
    """Return {heading: rows} for every `## ` section that contains a pipe table.

    Rows are dicts keyed by the table's own header cells, values kept as stripped strings.
    """
    tables: dict[str, list[dict[str, str]]] = {}
    heading: str | None = None
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if line.startswith("## "):
            heading = line[3:].strip()
            index += 1
            continue
        if (
            heading is not None
            and line.startswith("|")
            and index + 1 < len(lines)
            and _is_separator(lines[index + 1])
        ):
            header = _split_row(line)
            rows: list[dict[str, str]] = []
            cursor = index + 2
            while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                rows.append(dict(zip(header, _split_row(lines[cursor]))))
                cursor += 1
            tables[heading] = rows
            index = cursor
            continue
        index += 1
    return tables


def _table_rows(
    tables: dict[str, list[dict[str, str]]],
    section: str,
    columns: tuple[str, ...],
    keys: tuple[str, ...],
) -> list[dict]:
    """Parse one section's table into rows keyed by `keys`, numeric columns as floats."""
    rows = tables.get(section)
    if not rows:
        raise ValueError(f"missing markdown table under section {section!r}")
    header = tuple(rows[0])
    if header != columns:
        raise ValueError(f"section {section!r} columns {header} != expected {columns}")
    parsed: list[dict] = []
    for row in rows:
        parsed.append(
            {
                key: (row[column] if column == "candidate" else float(row[column]))
                for key, column in zip(keys, columns)
            }
        )
    return parsed


def _load_json(raw: str, name: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{SOURCE_PATHS[name]} is not valid JSON: {exc}") from exc


def _check_artifact(payload: dict, name: str) -> None:
    expected = _EXPECTED_ARTIFACTS[name]
    actual = payload.get("artifact")
    if actual != expected:
        raise ValueError(
            f"{SOURCE_PATHS[name]} artifact {actual!r} != expected {expected!r}"
        )


def load_sources(repo_root: str | Path | None = None) -> Sources:
    """Read, validate and parse the six result files. Raises naming any missing or drifted file."""
    root = Path(repo_root) if repo_root is not None else REPO_ROOT

    missing = [
        name
        for name, relative in SOURCE_PATHS.items()
        if not (root / relative).is_file()
    ]
    if missing:
        details = ", ".join(f"{name} ({SOURCE_PATHS[name]})" for name in missing)
        raise FileNotFoundError(f"missing result file(s): {details}")

    raw_text = {name: _read(root / relative) for name, relative in SOURCE_PATHS.items()}

    out_of_time_lock = _load_json(raw_text["out_of_time_lock"], "out_of_time_lock")
    _check_artifact(out_of_time_lock, "out_of_time_lock")
    for key in ("results", "decision"):
        if key not in out_of_time_lock:
            raise ValueError(f"{SOURCE_PATHS['out_of_time_lock']} has no {key!r}")
    missing_decision = [
        key for key in _DECISION_KEYS if key not in out_of_time_lock["decision"]
    ]
    if missing_decision:
        raise ValueError(
            f"{SOURCE_PATHS['out_of_time_lock']} decision is missing {missing_decision}"
        )

    metrics_by_service = _load_json(
        raw_text["metrics_by_service"], "metrics_by_service"
    )
    _check_artifact(metrics_by_service, "metrics_by_service")

    seasonality = _load_json(raw_text["seasonality"], "seasonality")
    _check_artifact(seasonality, "seasonality")

    municipality_segmentation = _load_json(
        raw_text["municipality_segmentation"], "municipality_segmentation"
    )
    _check_artifact(municipality_segmentation, "municipality_segmentation")

    uncertainty = _load_json(raw_text["uncertainty"], "uncertainty")
    _check_artifact(uncertainty, "uncertainty")

    tables = _parse_tables(raw_text["overfitting_diagnostics"])
    gap_by_fold = _table_rows(tables, _GAP_SECTION, _GAP_COLUMNS, _GAP_KEYS)
    learning_curve = _table_rows(
        tables, _LEARNING_SECTION, _LEARNING_COLUMNS, _LEARNING_KEYS
    )

    return Sources(
        repo_root=root,
        paths=dict(SOURCE_PATHS),
        raw_text=raw_text,
        out_of_time_lock=out_of_time_lock,
        gap_by_fold=gap_by_fold,
        learning_curve=learning_curve,
        metrics_by_service=metrics_by_service,
        seasonality=seasonality,
        municipality_segmentation=municipality_segmentation,
        uncertainty=uncertainty,
    )
