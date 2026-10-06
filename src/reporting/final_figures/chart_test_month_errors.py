"""Category 1 (#182): errors over the new test months.

Two figures, both plotted from `assets/final_model/out_of_time_lock_2025.json` and nothing
else:

- `test_month_errors_by_candidate_2025.png`: one line per candidate across the five test
  months plus the pooled point, the transparent rate table drawn thicker in the reserved
  benchmark color.
- `test_month_decision_margin_2025.png`: each challenger's pooled improvement as a horizontal
  bar, the rate table baseline and the pre-registered decision margin as vertical lines.

Every value plotted is read from the lock; nothing is recomputed.
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import matplotlib.pyplot as plt  # noqa: E402

from src.final_model import config  # noqa: E402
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

CATEGORY = "test_month_errors"

_SERVICE = "all"
_POPULATION = "all"
_ERRORS_FILENAME = "test_month_errors_by_candidate_2025.png"
_MARGIN_FILENAME = "test_month_decision_margin_2025.png"


def _series_values(
    results: list[dict], candidate: str, months: list[str]
) -> list[float]:
    """The stored exposure-weighted MAE per month for one candidate, in `months` order."""
    by_month = {
        row["month"]: row["value"]
        for row in results
        if row["candidate"] == candidate
        and row["metric"] == config.PRIMARY_METRIC
        and row["service"] == _SERVICE
        and row["population"] == _POPULATION
    }
    missing = [month for month in months if month not in by_month]
    if missing:
        raise ValueError(
            f"no {config.PRIMARY_METRIC} value for {candidate!r} in months {missing}"
        )
    return [by_month[month] for month in months]


def _errors_figure(sources: Sources) -> FigureSpec:
    decision = sources.out_of_time_lock["decision"]
    results = sources.out_of_time_lock["results"]
    months = captions.ordered_test_months(sources)
    reference = decision["reference"]
    order = captions.candidate_ids(sources)

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    for index, candidate in enumerate(order):
        is_benchmark = candidate == reference
        ax.plot(
            months,
            _series_values(results, candidate, months),
            marker="o",
            color=BENCHMARK_COLOR if is_benchmark else series_color(index),
            linewidth=3.0 if is_benchmark else 1.6,
            label=candidate,
            zorder=3 if is_benchmark else 2,
        )

    cap = captions.test_month_errors_captions(sources)
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="candidate", ncol=2)
    return FigureSpec(_ERRORS_FILENAME, fig, cap, [SOURCE_PATHS["out_of_time_lock"]])


def _decision_margin_figure(sources: Sources) -> FigureSpec:
    decision = sources.out_of_time_lock["decision"]
    challengers = sorted(
        decision["challengers"],
        key=lambda candidate: decision["challengers"][candidate]["improvement"],
    )
    improvements = [
        decision["challengers"][candidate]["improvement"] for candidate in challengers
    ]

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    positions = list(range(len(challengers)))
    ax.barh(
        positions,
        improvements,
        height=0.6,
        color=[series_color(index) for index in positions],
    )
    ax.set_yticks(positions)
    ax.set_yticklabels(challengers)

    cap = captions.test_month_decision_margin_captions(sources)
    ax.axvline(0.0, color=BENCHMARK_COLOR, linewidth=2.0, label=cap["reference_label"])
    ax.axvline(
        decision["margin"],
        color=BENCHMARK_COLOR,
        linewidth=1.6,
        linestyle="--",
        label=cap["margin_label"],
    )

    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(loc="upper left")
    return FigureSpec(_MARGIN_FILENAME, fig, cap, [SOURCE_PATHS["out_of_time_lock"]])


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-1 figure. The caller owns saving and closing them."""
    return [_errors_figure(sources), _decision_margin_figure(sources)]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
