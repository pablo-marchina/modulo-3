"""Every title, axis label and series label of every final figure (#182).

Strings are assembled here from values read out of the source files plus fixed connectors, so
no chart module hand-types figure-specific prose. Raw ids (metric, candidate, reference) are
used exactly as they appear in the result files. `ordered_test_months` is the shared month
axis (decision month order plus the pooled point read from the results).
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.final_model import config  # noqa: E402
from src.reporting.final_figures.sources import Sources  # noqa: E402


def ordered_test_months(sources: Sources) -> list[str]:
    """The month axis: the decision month order plus the pooled point, both read from the lock."""
    decision = sources.out_of_time_lock["decision"]
    result_months = {row["month"] for row in sources.out_of_time_lock["results"]}
    pooled = sorted(result_months - set(decision["months"]))
    if len(pooled) != 1:
        raise ValueError(
            f"expected exactly one pooled month beyond decision.months, got {pooled}"
        )
    return list(decision["months"]) + pooled


def candidate_ids(sources: Sources) -> list[str]:
    """The reference first, then the challenger ids sorted, all raw as they appear in the lock."""
    decision = sources.out_of_time_lock["decision"]
    return [decision["reference"]] + sorted(decision["challengers"])


def test_month_errors_captions(sources: Sources) -> dict:
    """Captions for the test-month error line chart (category 1, figure 1)."""
    test_months = list(sources.out_of_time_lock["decision"]["months"])
    metric = config.PRIMARY_METRIC
    return {
        "title": (
            f"{metric} by test month and candidate ({test_months[0]}-{test_months[-1]}, pooled)"
        ),
        "xlabel": "test month",
        "ylabel": metric,
        "series": candidate_ids(sources),
    }


def test_month_decision_margin_captions(sources: Sources) -> dict:
    """Captions for the decision-margin bar chart (category 1, figure 2)."""
    decision = sources.out_of_time_lock["decision"]
    reference = decision["reference"]
    metric = config.PRIMARY_METRIC
    return {
        "title": (
            f"Pooled {metric}: challenger improvement over {reference} "
            f"against margin {decision['margin']:.4f}"
        ),
        "xlabel": f"improvement in {metric} over {reference} (positive = challenger better)",
        "ylabel": "candidate",
        "series": candidate_ids(sources),
        # Line labels that would otherwise live in the chart module; kept here with the rest.
        "reference_label": f"{reference} (pooled {decision['reference_pooled']:.4f})",
        "margin_label": f"margin {decision['margin']:.4f}",
    }


def gap_candidates(sources: Sources) -> list[str]:
    """The overfitting report's candidate display names, in the report's own row order."""
    return [row["candidate"] for row in sources.gap_by_fold]


def train_vs_validation_gap_captions(sources: Sources) -> dict:
    """Captions for the train/validation MAE grouped bar (category 2, figure 1)."""
    return {
        "title": "Train vs validation MAE by candidate",
        "xlabel": "candidate",
        "ylabel": "exposure-weighted MAE",
        # The two bar series, worded exactly as the report's table columns.
        "series": ["train MAE", "validation MAE"],
    }


def train_validation_gap_learning_curve_captions(sources: Sources) -> dict:
    """Captions for the learning-curve line chart (category 2, figure 2)."""
    return {
        "title": "Learning curve: validation MAE by training-municipality share",
        "xlabel": "share of training municipalities (%)",
        "ylabel": "validation MAE",
        "series": [row["candidate"] for row in sources.learning_curve],
    }


def service_error_models(sources: Sources) -> list[str]:
    """The benchmark first, then the frozen Artifact 7 candidate order."""
    benchmark = sources.metrics_by_service["benchmark"]
    return [benchmark, *config.ART7_FROZEN_KEY_ORDER]


def service_errors_captions(sources: Sources) -> dict:
    """Captions for the per-service absolute-error grouped bar (category 3, figure 1)."""
    metric = sources.metrics_by_service["primary_metric"]
    return {
        "title": f"{metric} by service and model",
        "xlabel": "service",
        "ylabel": metric,
        "series": service_error_models(sources),
    }


def service_errors_relative_captions(sources: Sources) -> dict:
    """Captions for the per-service relative-error view (category 3, figure 2)."""
    interpretation = sources.metrics_by_service["interpretation"]
    imaging = interpretation["imaging_service"]
    return {
        "title": "MAE relative to observed rate by service and model",
        "xlabel": "service",
        "ylabel": "mae_to_observed_rate",
        "series": service_error_models(sources),
        # Figure annotation that carries the imaging-masking point; built from the source values.
        "imaging_note": (
            f"{imaging}: {interpretation['imaging_event_share_pct']:.1f}% of events, "
            f"{interpretation['imaging_exposure_share_pct']:.1f}% of exposure"
        ),
    }


def seasonality_services(sources: Sources) -> list[str]:
    """The seasonal-index services, in the pre-registered config order."""
    keys = sources.seasonality["seasonal_index"]["values"]
    missing = [service for service in config.SERVICES if service not in keys]
    if missing:
        raise ValueError(f"seasonal index lacks services {missing}")
    return list(config.SERVICES)


def seasonal_index_captions(sources: Sources) -> dict:
    """Captions for the per-service seasonal-index line chart (category 4, figure 1)."""
    labels = list(sources.seasonality["month_labels"])
    return {
        "title": f"Seasonal index by service ({labels[0]} to {labels[-1]})",
        "xlabel": "month",
        "ylabel": "seasonal index",
        "series": seasonality_services(sources),
        # The 1.0 reference line; the index is each service's month over its pooled annual rate.
        "reference_label": "annual average",
    }


def october_imaging_check_captions(sources: Sources) -> dict:
    """Captions for the October breast-imaging constant-rate-band check (category 4, figure 2)."""
    check = sources.seasonality["october_imaging_check"]
    label = sources.seasonality["month_labels"][
        sources.seasonality["months"].index(check["reference_month"])
    ]
    category = check["category"]
    return {
        "title": (
            f"{category} monthly rate per 1,000: {label} "
            "against the constant-rate null band"
        ),
        "xlabel": "month",
        "ylabel": f"{category} rate per 1,000",
        "series": [category],
        "band_label": "constant-rate null band",
        "null_label": "constant-rate null center",
        "marker_label": label,
    }


def municipality_segments(sources: Sources) -> list[str]:
    """The segment labels in the source's own stored order."""
    segments = sources.municipality_segmentation["segments"]
    return [segment["segment_label"] for segment in segments]


def municipality_segment_sizes_captions(sources: Sources) -> dict:
    """Captions for the segment size bars (category 5, figure 1)."""
    month = sources.municipality_segmentation["reference_month"]
    return {
        "title": f"Municipality segment sizes ({month})",
        "xlabel": "segment",
        "ylabel": "n_municipalities",
        # The second panel's unit; the two panels share the segment axis.
        "share_ylabel": "exposure_share",
        "series": ["n_municipalities", "exposure_share"],
    }


def municipality_segment_gap_captions(sources: Sources) -> dict:
    """Captions for the observed-vs-predicted rate-gap heatmap (category 5, figure 2)."""
    month = sources.municipality_segmentation["reference_month"]
    return {
        "title": (f"Observed vs predicted rate gap by segment and service ({month})"),
        "xlabel": "segment",
        "ylabel": "service",
        "series": list(config.SERVICES),
        "colorbar_label": "gap (observed rate - predicted rate), events per 1,000",
    }


def prediction_range_coverage_services(sources: Sources) -> list[str]:
    """The coverage services, in the pre-registered config order."""
    rows = sources.uncertainty["coverage"]["by_service"]
    present = {row["service"] for row in rows}
    missing = [service for service in config.SERVICES if service not in present]
    if missing:
        raise ValueError(f"prediction range coverage lacks services {missing}")
    return list(config.SERVICES)


def prediction_range_coverage_by_service_captions(sources: Sources) -> dict:
    """Captions for the per-service coverage bars (category 6, figure 1)."""
    coverage = sources.uncertainty["coverage"]
    overall = coverage["overall"]
    month = sources.uncertainty["reference_month_iso"]
    return {
        "title": f"Prediction dispersion range coverage by service ({month})",
        "xlabel": "service",
        "ylabel": "coverage",
        "series": ["row_coverage", "exposure_weighted_coverage"],
        # The two overall reference lines, one per bar series, read from coverage.overall.
        "overall_row_label": f"overall row coverage {overall['row_coverage']:.4f}",
        "overall_exposure_label": (
            "overall exposure-weighted coverage "
            f"{overall['exposure_weighted_coverage']:.4f}"
        ),
        # The source's own name for the range, carried so the figure never mislabels it.
        "terminology_note": sources.uncertainty["terminology"],
    }


def prediction_range_coverage_by_exposure_band_captions(sources: Sources) -> dict:
    """Captions for the per-exposure-band coverage bars (category 6, figure 2)."""
    month = sources.uncertainty["reference_month_iso"]
    return {
        "title": (f"Prediction dispersion range coverage by exposure band ({month})"),
        "xlabel": "exposure band (active beneficiaries)",
        "ylabel": "coverage",
        "series": ["row_coverage", "exposure_weighted_coverage"],
    }
