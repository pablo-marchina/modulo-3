"""The single shared matplotlib style for every final-report figure (#182).

Every chart module calls `apply_theme()` once and saves through `save_figure()`. There is one
series palette and one reserved benchmark color, so a candidate reads the same across every
category and the benchmark reads the same everywhere. `save_figure` fixes the dpi, the tight
bbox and the PNG metadata, and closes the figure, so repeated runs write byte-identical files.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless; must run before the pyplot import below

import matplotlib.pyplot as plt  # noqa: E402

FIG_DPI = 200

# Reserved benchmark color: the transparent rate table always uses this, so it is never
# assigned to a challenger series in any category.
BENCHMARK_COLOR = "#000000"

# Okabe-Ito colorblind-safe series palette, cycled by ordering index for non-benchmark series.
PALETTE = (
    "#E69F00",  # orange
    "#56B4E9",  # sky blue
    "#009E73",  # bluish green
    "#0072B2",  # blue
    "#D55E00",  # vermillion
    "#CC79A7",  # reddish purple
    "#F0E442",  # yellow
)

# Fixed figure size; every chart uses this so the package reads as one artifact.
FIGSIZE_WIDE = (10.0, 5.5)


def apply_theme() -> None:
    """Set the fixed rcParams shared by every figure. Call once before building figures."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "legend.fontsize": 9,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "axes.axisbelow": True,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.dpi": FIG_DPI,
            "savefig.dpi": FIG_DPI,
            "savefig.bbox": "tight",
        }
    )


def series_color(index: int) -> str:
    """The palette color for the `index`-th non-benchmark series, cycled if it overflows."""
    return PALETTE[index % len(PALETTE)]


def save_figure(fig, path) -> Path:
    """Save one figure to `path` with fixed dpi/metadata, then close it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=FIG_DPI, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    return path
