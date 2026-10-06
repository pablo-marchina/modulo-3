"""Category 2 (#182): overfitting diagnostics.

Two figures, both plotted from `assets/final_model/overfitting_diagnostics_202507.md` and
nothing else:

- `train_vs_validation_gap_202507.png`: grouped bars per candidate, training MAE beside
  validation MAE, read from the report's "Train vs validation gap per fold" table.
- `train_validation_gap_learning_curve_202507.png`: one line per candidate across the
  10/25/50/75/100% training-municipality shares, read from the report's "Learning curve" table.

Every value plotted is read from the report's parsed tables; nothing is recomputed. The min/max
gap columns are deliberately not drawn: they describe the gap, not the MAE bars.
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

CATEGORY = "train_validation_gap"

_GAP_FILENAME = "train_vs_validation_gap_202507.png"
_LEARNING_CURVE_FILENAME = "train_validation_gap_learning_curve_202507.png"

# The transparent rate table is the benchmark of every category; this report labels it this way.
_BENCHMARK_CANDIDATE = "rate table"

# The learning-curve x positions the report's columns are named for ("10%", ..., "100%").
_LEARNING_SHARES = (10, 25, 50, 75, 100)

_BAR_WIDTH = 0.38


def _check_benchmark(sources: Sources) -> None:
    candidates = captions.gap_candidates(sources)
    if _BENCHMARK_CANDIDATE not in candidates:
        raise ValueError(
            f"overfitting report candidates {candidates} lack the benchmark "
            f"{_BENCHMARK_CANDIDATE!r}"
        )


def _gap_figure(sources: Sources) -> FigureSpec:
    cap = captions.train_vs_validation_gap_captions(sources)
    rows = sources.gap_by_fold
    positions = list(range(len(rows)))
    train = [row["train_mae"] for row in rows]
    validation = [row["validation_mae"] for row in rows]

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    ax.bar(
        [pos - _BAR_WIDTH / 2 for pos in positions],
        train,
        _BAR_WIDTH,
        label=cap["series"][0],
        color=series_color(0),
    )
    ax.bar(
        [pos + _BAR_WIDTH / 2 for pos in positions],
        validation,
        _BAR_WIDTH,
        label=cap["series"][1],
        color=series_color(1),
    )

    ax.set_xticks(positions)
    ax.set_xticklabels([row["candidate"] for row in rows], rotation=20, ha="right")
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="series", ncol=2)
    return FigureSpec(
        _GAP_FILENAME, fig, cap, [SOURCE_PATHS["overfitting_diagnostics"]]
    )


def _learning_curve_figure(sources: Sources) -> FigureSpec:
    cap = captions.train_validation_gap_learning_curve_captions(sources)
    shares = list(_LEARNING_SHARES)
    keys = [f"pct_{share}" for share in shares]

    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    for index, row in enumerate(sources.learning_curve):
        candidate = row["candidate"]
        is_benchmark = candidate == _BENCHMARK_CANDIDATE
        ax.plot(
            shares,
            [row[key] for key in keys],
            marker="o",
            color=BENCHMARK_COLOR if is_benchmark else series_color(index),
            linewidth=3.0 if is_benchmark else 1.6,
            label=candidate,
            zorder=3 if is_benchmark else 2,
        )

    ax.set_xticks(shares)
    ax.set_xticklabels([f"{share}%" for share in shares])
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="candidate", ncol=2)
    return FigureSpec(
        _LEARNING_CURVE_FILENAME,
        fig,
        cap,
        [SOURCE_PATHS["overfitting_diagnostics"]],
    )


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-2 figure. The caller owns saving and closing them."""
    _check_benchmark(sources)
    return [_gap_figure(sources), _learning_curve_figure(sources)]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
