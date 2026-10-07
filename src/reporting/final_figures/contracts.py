"""The one data contract every final-figure chart module returns (#182).

`FigureSpec` carries a rendered figure plus the three things the build step and the future
checksum manifest need: the target file name, the captions (all assembled in `captions.py`),
and the repo-relative result files the figure was plotted from.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # only for type checkers; never imported at runtime
    import matplotlib.figure


@dataclass
class FigureSpec:
    """One figure ready to be saved into `assets/final_model/report_figures/`.

    filename: target file name, e.g. "test_month_errors_by_candidate_2025.png".
    figure:   the matplotlib Figure; the build step owns saving and closing it.
    captions: {"title", "xlabel", "ylabel", "series"} strings, all built in `captions.py`.
    sources:  repo-relative result-file paths this figure is plotted from.
    """

    filename: str
    figure: "matplotlib.figure.Figure"
    captions: dict
    sources: list[str]
