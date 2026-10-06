"""Category 6 (#182): prediction dispersion-range coverage, July 2025.

Two figures, both plotted from `assets/final_model/uncertainty_202507.json` and nothing else:

- `prediction_range_coverage_by_service_202507.png`: grouped bars per service of the stored
  `row_coverage` and `exposure_weighted_coverage`, with the two `coverage.overall` levels drawn
  as reference lines and the source's own range terminology annotated.
- `prediction_range_coverage_by_exposure_band_202507.png`: the same two coverage measures per
  stored exposure band, in the file's own band order.

The range is never called a confidence interval; the source's own word for it is carried
through from the result file. Every value plotted is a stored record value; nothing is
recomputed.
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import matplotlib.pyplot as plt  # noqa: E402

from src.reporting.final_figures import captions  # noqa: E402
from src.reporting.final_figures.contracts import FigureSpec  # noqa: E402
from src.reporting.final_figures.sources import (  # noqa: E402
    SOURCE_PATHS,
    Sources,
    load_sources,
)
from src.reporting.final_figures.style import (  # noqa: E402
    FIGSIZE_WIDE,
    apply_theme,
    save_figure,
    series_color,
)

CATEGORY = "prediction_ranges"

_BY_SERVICE_FILENAME = "prediction_range_coverage_by_service_202507.png"
_BY_EXPOSURE_BAND_FILENAME = "prediction_range_coverage_by_exposure_band_202507.png"

_GROUP_WIDTH = 0.8

# Coverage is a fraction of rows, so every panel shares the full [0, 1] axis.
_COVERAGE_LIMIT = (0.0, 1.0)


def _service_rows(sources: Sources) -> dict[str, dict]:
    """The per-service coverage records, reordered to the pre-registered config order."""
    rows = sources.uncertainty["coverage"]["by_service"]
    by_service = {row["service"]: row for row in rows}
    services = captions.prediction_range_coverage_services(sources)
    missing = [service for service in services if service not in by_service]
    if missing:
        raise ValueError(f"prediction range coverage lacks service rows for {missing}")
    return {service: by_service[service] for service in services}


def _grouped_coverage_bars(
    ax,
    positions: list[int],
    categories: list[str],
    values: list[list[float]],
    series: list[str],
) -> None:
    """Draw one bar per (category, series) pair, walked in declared order for stable colors."""
    width = _GROUP_WIDTH / len(series)
    for index, field in enumerate(series):
        offset = (index - (len(series) - 1) / 2) * width
        ax.bar(
            [position + offset for position in positions],
            values[index],
            width,
            label=field,
            color=series_color(index),
        )
    ax.set_xticks(positions)
    ax.set_xticklabels(categories, rotation=20, ha="right")


def _coverage_by_service_figure(sources: Sources) -> FigureSpec:
    cap = captions.prediction_range_coverage_by_service_captions(sources)
    rows = _service_rows(sources)
    services = list(rows)
    series = cap["series"]
    overall = sources.uncertainty["coverage"]["overall"]

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    _grouped_coverage_bars(
        ax,
        list(range(len(services))),
        services,
        [[rows[service][field] for service in services] for field in series],
        series,
    )

    overall_lines = (
        ("row_coverage", cap["overall_row_label"]),
        ("exposure_weighted_coverage", cap["overall_exposure_label"]),
    )
    for index, (field, label) in enumerate(overall_lines):
        ax.axhline(
            overall[field],
            color=series_color(index),
            linewidth=1.4,
            linestyle="--",
            label=label,
        )

    ax.set_ylim(*_COVERAGE_LIMIT)
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="measure", ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.24))
    ax.annotate(
        cap["terminology_note"],
        xy=(0.0, 1.0),
        xycoords="axes fraction",
        xytext=(6, -10),
        textcoords="offset points",
        ha="left",
        va="top",
        fontsize=9,
    )
    return FigureSpec(_BY_SERVICE_FILENAME, fig, cap, [SOURCE_PATHS["uncertainty"]])


def _coverage_by_exposure_band_figure(sources: Sources) -> FigureSpec:
    cap = captions.prediction_range_coverage_by_exposure_band_captions(sources)
    rows = list(sources.uncertainty["coverage"]["by_exposure_band"])
    bands = [row["exposure_band"] for row in rows]
    series = cap["series"]

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    _grouped_coverage_bars(
        ax,
        list(range(len(bands))),
        bands,
        [[row[field] for row in rows] for field in series],
        series,
    )

    ax.set_ylim(*_COVERAGE_LIMIT)
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="measure", ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.24))
    return FigureSpec(
        _BY_EXPOSURE_BAND_FILENAME, fig, cap, [SOURCE_PATHS["uncertainty"]]
    )


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-6 figure. The caller owns saving and closing them."""
    return [
        _coverage_by_service_figure(sources),
        _coverage_by_exposure_band_figure(sources),
    ]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
