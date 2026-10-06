"""Category 5 (#182): municipality segmentation, July 2025.

Two figures, both plotted from `assets/final_model/municipality_segmentation_202507.json` and
nothing else:

- `municipality_segment_sizes_202507.png`: two panels, the segment municipality count and the
  segment share of the July 2025 exposure.
- `municipality_segment_rate_gap_202507.png`: a diverging heatmap of the observed-minus-predicted
  rate gap per segment and service, annotated per cell.

Every value plotted is a stored record value; nothing is recomputed.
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

CATEGORY = "municipality_groups"

_SEGMENT_SIZES_FILENAME = "municipality_segment_sizes_202507.png"
_SEGMENT_RATE_GAP_FILENAME = "municipality_segment_rate_gap_202507.png"

# Above half the strongest gap, the cell fill is dark enough that its annotation goes white.
_DARK_CELL_FRACTION = 0.5


def _segment_sizes_figure(sources: Sources) -> FigureSpec:
    cap = captions.municipality_segment_sizes_captions(sources)
    segments = sources.municipality_segmentation["segments"]
    labels = [segment["segment_label"] for segment in segments]
    positions = list(range(len(segments)))

    fig, (count_ax, share_ax) = plt.subplots(1, 2, figsize=FIGSIZE_WIDE)
    count_ax.bar(
        positions,
        [segment["n_municipalities"] for segment in segments],
        color=series_color(0),
    )
    share_ax.bar(
        positions,
        [segment["exposure_share"] for segment in segments],
        color=series_color(1),
    )

    for ax, ylabel in (
        (count_ax, cap["ylabel"]),
        (share_ax, cap["share_ylabel"]),
    ):
        ax.set_xticks(positions)
        ax.set_xticklabels(labels)
        ax.set_xlabel(cap["xlabel"])
        ax.set_ylabel(ylabel)

    fig.suptitle(cap["title"])
    return FigureSpec(
        _SEGMENT_SIZES_FILENAME,
        fig,
        cap,
        [SOURCE_PATHS["municipality_segmentation"]],
    )


def _segment_rate_gap_figure(sources: Sources) -> FigureSpec:
    cap = captions.municipality_segment_gap_captions(sources)
    segments = sources.municipality_segmentation["segments"]
    segment_labels = [segment["segment_label"] for segment in segments]
    services = cap["series"]
    matrix = [
        [segment[f"gap_{service}"] for segment in segments] for service in services
    ]

    strongest = max(abs(value) for row in matrix for value in row)
    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    image = ax.imshow(
        matrix,
        cmap="coolwarm",
        vmin=-strongest,
        vmax=strongest,
        aspect="auto",
    )

    for row_index, row in enumerate(matrix):
        for column_index, value in enumerate(row):
            dark = abs(value) > strongest * _DARK_CELL_FRACTION
            ax.text(
                column_index,
                row_index,
                f"{value:+.3f}",
                ha="center",
                va="center",
                fontsize=9,
                color="white" if dark else "black",
            )

    ax.set_xticks(range(len(segment_labels)))
    ax.set_xticklabels(segment_labels)
    ax.set_yticks(range(len(services)))
    ax.set_yticklabels(services)
    colorbar = fig.colorbar(image, ax=ax)
    colorbar.set_label(cap["colorbar_label"])
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    return FigureSpec(
        _SEGMENT_RATE_GAP_FILENAME,
        fig,
        cap,
        [SOURCE_PATHS["municipality_segmentation"]],
    )


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-5 figure. The caller owns saving and closing them."""
    return [_segment_sizes_figure(sources), _segment_rate_gap_figure(sources)]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
