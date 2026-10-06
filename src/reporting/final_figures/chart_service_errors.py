"""Category 3 (#182): errors per service.

Two figures, both plotted from `assets/final_model/metrics_by_service_202507.json` and nothing
else:

- `service_errors_202507.png`: grouped bars per service, one series per model, of the frozen
  `exposure_weighted_mae`, using the five per-service rows only (never `ALL_SERVICES`).
- `service_errors_relative_202507.png`: the imaging-masking view, `mae_to_observed_rate` per
  service and model as a dot plot, annotated with imaging's event share against its exposure
  share so the reader sees imaging's outsized weight.

Every value plotted is a stored record value; nothing is recomputed.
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

CATEGORY = "service_errors"

_ERRORS_FILENAME = "service_errors_202507.png"
_RELATIVE_FILENAME = "service_errors_relative_202507.png"

# The five service groups, in the pre-registered config order, plus the pooled row to exclude.
_SERVICES = list(config.SERVICES)
_ALL_SERVICES = "ALL_SERVICES"

# The stored per-service field the relative view plots.
_RELATIVE_FIELD = "mae_to_observed_rate"

_GROUP_WIDTH = 0.8


def _rows_by_model_service(
    payload: dict, models: list[str], services: list[str]
) -> dict[tuple[str, str], dict]:
    """Index the per-service records by (model, service), raising if any pair is missing."""
    rows = [row for row in payload["records"] if row["service"] != _ALL_SERVICES]
    by_key = {(row["model"], row["service"]): row for row in rows}

    record_models = {row["model"] for row in rows}
    if record_models != set(models):
        raise ValueError(
            f"metrics_by_service models {sorted(record_models)} != expected {sorted(models)}"
        )
    missing = [
        (model, service)
        for model in models
        for service in services
        if (model, service) not in by_key
    ]
    if missing:
        raise ValueError(
            f"metrics_by_service is missing per-service rows for {missing}"
        )
    return by_key


def _service_errors_figure(sources: Sources) -> FigureSpec:
    cap = captions.service_errors_captions(sources)
    payload = sources.metrics_by_service
    metric = payload["primary_metric"]
    benchmark = payload["benchmark"]
    models = cap["series"]
    services = _SERVICES
    by_key = _rows_by_model_service(payload, models, services)

    width = _GROUP_WIDTH / len(models)
    positions = list(range(len(services)))
    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)
    for index, model in enumerate(models):
        offset = (index - (len(models) - 1) / 2) * width
        values = [by_key[(model, service)][metric] for service in services]
        ax.bar(
            [position + offset for position in positions],
            values,
            width,
            label=model,
            color=BENCHMARK_COLOR if model == benchmark else series_color(index),
        )

    ax.set_xticks(positions)
    ax.set_xticklabels(services, rotation=20, ha="right")
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="model", ncol=2)
    return FigureSpec(_ERRORS_FILENAME, fig, cap, [SOURCE_PATHS["metrics_by_service"]])


def _relative_figure(sources: Sources) -> FigureSpec:
    cap = captions.service_errors_relative_captions(sources)
    payload = sources.metrics_by_service
    benchmark = payload["benchmark"]
    imaging = payload["interpretation"]["imaging_service"]
    models = cap["series"]
    services = _SERVICES
    by_key = _rows_by_model_service(payload, models, services)

    spacing = 0.6 / len(models)
    positions = list(range(len(services)))
    fig, ax = plt.subplots(figsize=FIGSIZE_WIDE)

    if imaging in services:
        ax.axvspan(
            services.index(imaging) - 0.5,
            services.index(imaging) + 0.5,
            color="0.7",
            alpha=0.15,
            zorder=0,
        )

    for index, model in enumerate(models):
        offset = (index - (len(models) - 1) / 2) * spacing
        values = [by_key[(model, service)][_RELATIVE_FIELD] for service in services]
        ax.plot(
            [position + offset for position in positions],
            values,
            marker="o",
            linestyle="none",
            color=BENCHMARK_COLOR if model == benchmark else series_color(index),
            label=model,
        )

    ax.set_xticks(positions)
    ax.set_xticklabels(services, rotation=20, ha="right")
    ax.set_title(cap["title"])
    ax.set_xlabel(cap["xlabel"])
    ax.set_ylabel(cap["ylabel"])
    ax.legend(title="model", ncol=2)
    if imaging in services:
        ax.annotate(
            cap["imaging_note"],
            xy=(services.index(imaging), 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(8, -12),
            textcoords="offset points",
            ha="left",
            va="top",
            fontsize=9,
        )
    return FigureSpec(
        _RELATIVE_FILENAME, fig, cap, [SOURCE_PATHS["metrics_by_service"]]
    )


def build_figures(sources: Sources) -> list[FigureSpec]:
    """Build every category-3 figure. The caller owns saving and closing them."""
    return [_service_errors_figure(sources), _relative_figure(sources)]


if __name__ == "__main__":
    import tempfile

    apply_theme()
    _sources = load_sources(_REPO_ROOT)
    with tempfile.TemporaryDirectory() as _tmp:
        for _spec in build_figures(_sources):
            print(save_figure(_spec.figure, Path(_tmp) / _spec.filename))
