"""Category 4 (#182): 2025 seasonality patterns.

Two figures, both plotted from `assets/final_model/seasonality_2025.json` and nothing else:

- `seasonal_index_by_service_2025.png`: one line per service across the twelve 2025 months,
  the seasonal index (`rate[month] / pooled annual rate`) against a reference line at 1.0.
- `october_breast_imaging_check_2025.png`: the monthly `breast_imaging` rate per 1,000, the
  constant-rate Poisson null band taken from the October check, and the October point marked.

Every value plotted is read from the seasonality result; nothing is recomputed.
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
    BENCHMARK_COLOR,
    FIGSIZE_WIDE,
    apply_theme,
    save_figure,
    series_color,
)

CATEGORY = "seasonality_patterns"

_SEASONAL_INDEX_FILENAME = "seasonal_index_by_service_2025.png"
_OCTOBER_CHECK_FILENAME = "october_breast_imaging_check_2025.png"

# The seasonal index is a ratio to the annual average, so its neutral value is exactly 1.0.
_ANNUAL_AVERAGE = 1.0

# The service-grain monthly rows carry this sentinel in SG_UF_BENEFICIARIO.
_SERVICE_GRAIN = "ALL"


def _index_by_month(sources: Sources, service: str) -> list[float]:
    """One service's seasonal index in `months` order, raising if a month is absent."""
    months = sources.seasonality["months"]
    labels = sources.seasonality["month_labels"]
    if len(labels) != len(months):
        raise ValueError("seasonality months and month_labels differ in length")
    values = sources.seasonality["seasonal_index"]["values"][service]
    missing = [month for month in months if month not in values]
    if missing:
        raise ValueError(f"seasonal index for {service!r} lacks months {missing}")
    return [values[month] for month in months]


def _service_monthly_rates(sources: Sources, category: str) -> dict[str, float]:
    """The stored `rate_per_1000` per month for one service at the service grain."""
    rows = sources.seasonality["monthly_rates"]["values"]
    by_month = {
        row["reference_month"]: row["rate_per_1000"]
        for row in rows
        if row["category"] == category and row["SG_UF_BENEFICIARIO"] == _SERVICE_GRAIN
    }
    months = sources.seasonality["months"]
    missing = [month for month in months if month not in by_month]
    if missing:
        raise ValueError(
            f"monthly rates for {category!r} at grain {_SERVICE_GRAIN!r} "
            f"lack months {missing}"
        )
    return by_month


def _seasonal_index_figure(sources: Sources) -> FigureSpec:
    cap = captions.seasonal_index_captions(sources)
    labels = list(sources.seasonality["month_labels"])

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    for index, service in enumerate(cap["series"]):
        ax.plot(
            labels,
            _index_by_month(sources, service),
            marker="o",
            color=series_color(index),
            linewidth=1.6,
            label=service,
        )

    ax.axhline(
        _ANNUAL_AVERAGE,
        color=BENCHMARK_COLOR,
        linewidth=2.0,
        linestyle="--",
        label=cap["reference_label"],
        zorder=3,
    )
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="service", ncol=2)
    return FigureSpec(_SEASONAL_INDEX_FILENAME, fig, cap, [SOURCE_PATHS["seasonality"]])


def _october_check_figure(sources: Sources) -> FigureSpec:
    cap = captions.october_imaging_check_captions(sources)
    check = sources.seasonality["october_imaging_check"]
    category = check["category"]
    months = sources.seasonality["months"]
    labels = list(sources.seasonality["month_labels"])
    by_month = _service_monthly_rates(sources, category)

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    ax.plot(
        labels,
        [by_month[month] for month in months],
        marker="o",
        color=series_color(0),
        linewidth=1.6,
        label=category,
    )
    ax.axhspan(
        check["band_lower_per_1000"],
        check["band_upper_per_1000"],
        color=series_color(1),
        alpha=0.18,
        zorder=0,
        label=cap["band_label"],
    )
    ax.axhline(
        check["band_center_per_1000"],
        color=BENCHMARK_COLOR,
        linewidth=1.4,
        linestyle="--",
        label=cap["null_label"],
    )

    october = months.index(check["reference_month"])
    ax.plot(
        labels[october],
        check["rate_per_1000"],
        marker="o",
        markersize=11,
        markerfacecolor="none",
        markeredgecolor=BENCHMARK_COLOR,
        markeredgewidth=2.0,
        linestyle="none",
        label=cap["marker_label"],
        zorder=4,
    )

    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="series", ncol=2)
    return FigureSpec(_OCTOBER_CHECK_FILENAME, fig, cap, [SOURCE_PATHS["seasonality"]])


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-4 figure. The caller owns saving and closing them."""
    return [_seasonal_index_figure(sources), _october_check_figure(sources)]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
