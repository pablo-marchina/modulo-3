#!/usr/bin/env python3
"""Generate the Artifact 8 per-prediction dispersion ranges for the pre-registered fit month (#177).

Runs the municipality-level bootstrap in ``src/final_model/uncertainty.py`` against the fit-month
development table and writes the coverage report. The fit scope comes from
``src/final_model/config.py`` (``FIT_MONTH``), so this task and the pre-registration cannot drift.

    pixi run uncertainty-202507

Outputs (draws are row-level and stay Git-ignored; the report and manifest are committed):

- ``outputs/uncertainty/uncertainty_draws_<fit month>.csv``: the 200 refit rate tables.
- ``assets/final_model/uncertainty_<fit month>.md``: the coverage report.
- ``assets/final_model/uncertainty_<fit month>.json``: the same numbers, machine-readable.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "final_model"))

import config  # noqa: E402  (pre-registration: fit scope and the shared column names)
from uncertainty import (  # noqa: E402
    EXPOSURE_BAND_COLUMN,
    EXPOSURE_BAND_EDGES,
    INSUFFICIENT_SUPPORT,
    LOWER_PERCENTILE,
    MIN_MUNICIPALITIES_FOR_SUPPORT,
    N_DRAWS,
    RATE_COLUMN,
    SEED,
    STATUS_COLUMN,
    STRATUM_LEVEL,
    UPPER_PERCENTILE,
    coverage_table,
    oof_dispersion_coverage,
    overall_coverage,
    per_stratum_dispersion_range,
    with_exposure_bands,
)
from evaluation_benchmark import (  # noqa: E402  (sys.path set up by uncertainty import)
    BENCHMARK_STRATUM_KEYS,
    EXPOSURE_COLUMN,
    GROUP_COLUMN,
)

REFERENCE_MONTH = config.FIT_MONTH
REFERENCE_MONTH_ISO = f"{REFERENCE_MONTH[:4]}-{REFERENCE_MONTH[4:]}"
DATA_PATH = REPO / "data" / "interim" / f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
DRAWS_PATH = (
    REPO / "outputs" / "uncertainty" / f"uncertainty_draws_{REFERENCE_MONTH}.csv"
)
ASSET_DIR = REPO / "assets" / "final_model"
JSON_PATH = ASSET_DIR / f"uncertainty_{REFERENCE_MONTH}.json"
MD_PATH = ASSET_DIR / f"uncertainty_{REFERENCE_MONTH}.md"


def assert_shared_contract() -> None:
    """Fail early if config.py (pre-registration) and the shared benchmark disagree with this task."""
    mismatches = {}
    if config.REPO_ROOT != REPO:
        mismatches["repo_root"] = (str(config.REPO_ROOT), str(REPO))
    if config.GROUP_COLUMN != GROUP_COLUMN:
        mismatches["group_column"] = (config.GROUP_COLUMN, GROUP_COLUMN)
    if config.EXPOSURE_COLUMN != EXPOSURE_COLUMN:
        mismatches["exposure_column"] = (config.EXPOSURE_COLUMN, EXPOSURE_COLUMN)
    if config.TARGET_COLUMN != RATE_COLUMN:
        mismatches["target_column"] = (config.TARGET_COLUMN, RATE_COLUMN)
    if list(config.FEATURE_COLS) != list(BENCHMARK_STRATUM_KEYS):
        mismatches["stratum_keys"] = (
            list(config.FEATURE_COLS),
            list(BENCHMARK_STRATUM_KEYS),
        )
    if mismatches:
        raise ValueError(
            f"config.py and the shared benchmark disagree with this task: {mismatches}"
        )


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render_markdown(context: dict) -> str:
    def frame(records) -> str:
        return pd.DataFrame(records).to_markdown(index=False)

    overall = context["coverage"]["overall"]
    real = context["coverage"]["real_evidence"]
    edge_text = ", ".join(
        f"{edge:g}" for edge in EXPOSURE_BAND_EDGES if np.isfinite(edge)
    )
    top_edge = edge_text.split(", ")[-1]
    lines = [
        "# Per-prediction dispersion ranges (Artifact 8, issue #177)",
        "",
        f"Reference month: {context['reference_month_iso']} (development data, pre-registered fit "
        f"month from `config.FIT_MONTH`).",
        "",
        "> These are **model dispersion ranges**, not confidence intervals. The resampling unit is "
        "the municipality, not the row, so the usual confidence-interval interpretation does not "
        "apply. Call them ranges everywhere.",
        "",
        "## What this does",
        "",
        f"- Resamples the development municipalities with replacement {N_DRAWS} times with the "
        f"fixed seed {SEED}, and refits the stratified rate table on each draw.",
        "- Takes the 5th and 95th percentile of every stratum rate across the draws as that "
        "stratum's dispersion range.",
        "- Every prediction in a stratum gets that stratum's low and high; a stratum no draw "
        "produced falls back to the range of the per-draw overall mean rate.",
        "- Checks how often the range contains the real outcome on out-of-fold development rows, "
        "split by exposure size and by service.",
        "",
        "## Frozen constants",
        "",
        f"- Seed: `{SEED}` (the resampling seed; written down so the draws reproduce exactly).",
        f"- Draws: `{N_DRAWS}` resampled versions of the rate table.",
        f"- Range bounds: 5th and 95th percentiles.",
        f"- Resampling unit: `{GROUP_COLUMN}` (whole municipalities, never individual rows).",
        f"- Exposure band edges: {edge_text} (top band open, `{top_edge}+`); frozen "
        "20/40/60/80-percentile cuts of the July exposure table, so the bands do not shift with "
        "the reference month.",
        f"- Minimum municipalities for support: `{MIN_MUNICIPALITIES_FOR_SUPPORT}`; a stratum fed "
        f"by fewer municipalities is flagged `{INSUFFICIENT_SUPPORT}`.",
        "",
        "## Data",
        "",
        f"- Table: `{context['data']['path']}`.",
        f"- Development rows: {context['data']['development_rows']:,} in "
        f"{context['data']['development_municipalities']:,} municipalities, "
        f"{context['data']['strata']:,} strata.",
        "- Sealed-holdout rows are excluded before any fit or draw.",
        "",
        "## The saved draws (reusable)",
        "",
        f"- Long table at `{context['draws']['path']}`: one row per (draw, stratum), "
        f"{context['draws']['rows']:,} rows.",
        f"- SHA-256: `{context['draws']['sha256']}`.",
        "- This file is Git-ignored (row-level output). The seed above reproduces it exactly; the "
        "hash lets a reviewer confirm the reused draws match this run.",
        "",
        "## Coverage on out-of-fold development rows",
        "",
        "For each municipality GroupKFold fold, the point prediction and the dispersion draws are "
        "built from that fold's training municipalities only and applied to the held-out fold. "
        "Neither the prediction nor its range has seen the checked rows.",
        "",
        f"Overall: {overall['row_coverage']:.3f} of rows covered "
        f"({overall['n_covered']:,} of {overall['n_rows']:,}); "
        f"exposure-weighted coverage {overall['exposure_weighted_coverage']:.3f}; "
        f"median range width {overall['median_range_width_per_1000']:.3f} per 1,000; "
        f"{overall['share_zero_width']:.1%} of rows have a zero-width range (an all-zero stratum).",
        "",
        f"Restricting to the {overall['n_rows_positive_width']:,} rows with a range of positive "
        f"width, row coverage is {overall['row_coverage_positive_width']:.3f} and exposure-weighted "
        f"coverage is {overall['exposure_weighted_coverage_positive_width']:.3f}. The headline "
        f"figure is dominated by the {overall['share_zero_width']:.1%} zero-width rows, which are "
        "covered by construction (their rate is 0 in every draw).",
        "",
        f"Real evidence (supported strata only, {real['n_rows']:,} rows): "
        f"{real['row_coverage']:.3f} of rows covered, exposure-weighted "
        f"{real['exposure_weighted_coverage']:.3f}.",
        "",
        "### By exposure size",
        "",
        frame(context["coverage"]["by_exposure_band"]),
        "",
        "### By service",
        "",
        frame(context["coverage"]["by_service"]),
        "",
        "### By dispersion status",
        "",
        frame(context["coverage"]["by_dispersion_status"]),
        "",
        "### Thin-support strata (insufficient support)",
        "",
        frame(context["thin_strata"]),
        "",
        "## How to read this, and limits",
        "",
        f"- The range is a property of the stratum rate estimate, so every row in a stratum shares "
        f"it. It reflects variation between municipalities, so a stratum present in few "
        f"municipalities gets a wide and less reliable range.",
        "- The percentiles are taken over the refit stratum rate, so the range describes how much "
        "the estimated rate moves when municipalities are resampled. An individual held-out "
        "municipality spreads more than that, which is why the measured coverage is below the "
        "nominal 90% for some services and why this is not a confidence interval or a prediction "
        "interval.",
        "- Zero-width ranges are real: a stratum whose rows are all zero claims has rate 0 in every "
        "draw, so its low and high are both 0. Those rows are covered for free, so coverage is "
        "reported both over all rows and over only the positive-width rows; the positive-width "
        "figure is the one that shows how much evidence the range carries.",
        f"- A stratum fed by fewer than {MIN_MUNICIPALITIES_FOR_SUPPORT} municipalities is flagged "
        f"`{INSUFFICIENT_SUPPORT}`: it keeps a numeric range so it stays visible, but its rows are "
        "listed separately and excluded from the real-evidence aggregates, rather than silently "
        "taking the overall-mean range. The thin-support table additionally lists any stratum that "
        "fewer than all `n_draws` draws produced, as a diagnostic column.",
        "- The range is built from development municipalities only and is not rechecked against the "
        "sealed holdout, which stays used once in Artifact 7.",
        "- `n_draws_present` per stratum (in the JSON) shows how many of the 200 draws produced "
        "that stratum, and `n_municipalities` how many municipalities feed it; a small count means "
        "the range rests on few draws or few municipalities, and such strata appear in the "
        "thin-support table above.",
        "- The 200 draws are kept so later plan-level ranges can reuse the same resampled data "
        "instead of drawing their own.",
        "",
        "## Reproduce",
        "",
        "```bash",
        f"pixi run uncertainty-{REFERENCE_MONTH}",
        "```",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    assert_shared_contract()
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"{DATA_PATH} not found. This project data is Git-ignored; rebuild it with "
            "`pixi run rebuild-modeling-v2` before running this task."
        )

    data = pd.read_csv(DATA_PATH)
    development = data[data["split"] == "development"].reset_index(drop=True)
    if development.empty:
        raise ValueError(f"no development rows found in the {REFERENCE_MONTH} table.")
    if (development["split"] == "sealed_holdout").any():
        raise ValueError("sealed_holdout rows reached the development slice.")

    print(f"[1/4] canonical draws: {N_DRAWS} resamples, seed {SEED}")
    canonical = per_stratum_dispersion_range(development)
    DRAWS_PATH.parent.mkdir(parents=True, exist_ok=True)
    canonical.draws.to_csv(DRAWS_PATH, index=False)
    draws_hash = sha256_of(DRAWS_PATH)
    print(f"      wrote {DRAWS_PATH.relative_to(REPO)} ({len(canonical.draws):,} rows)")

    print(f"[2/4] out-of-fold coverage: {N_DRAWS} resamples per fold")
    oof = oof_dispersion_coverage(development)
    oof_banded = with_exposure_bands(oof)

    print("[3/4] coverage tables")
    overall_row = overall_coverage(oof, scope="all development rows")
    by_exposure = coverage_table(
        oof_banded, EXPOSURE_BAND_COLUMN, label="exposure_band"
    ).to_dict(orient="records")
    by_service = coverage_table(oof, "category", label="service").to_dict(
        orient="records"
    )
    by_status = coverage_table(oof, STATUS_COLUMN, label="dispersion_status").to_dict(
        orient="records"
    )

    # Real evidence drops only the insufficient-support strata; a well-supported stratum and the
    # (empty today) overall-fallback rows stay in.
    supported = oof[oof[STATUS_COLUMN] != INSUFFICIENT_SUPPORT]
    supported_banded = with_exposure_bands(supported)
    real_overall = overall_coverage(supported, scope="supported strata only")
    by_exposure_real = coverage_table(
        supported_banded, EXPOSURE_BAND_COLUMN, label="exposure_band"
    ).to_dict(orient="records")
    by_service_real = coverage_table(supported, "category", label="service").to_dict(
        orient="records"
    )

    # ``canonical.ranges`` already carries the per-stratum municipality count from
    # ``per_stratum_dispersion_range``. The status is municipality-based only, matching
    # ``attach_dispersion_range`` in ``uncertainty.py``: the out-of-fold path can judge support
    # only by municipality count, because each fold's draws are refit on that fold's training
    # municipalities, so ``n_draws_present`` is not comparable between the two paths.
    stratum_ranges = canonical.ranges.reset_index()
    stratum_ranges["dispersion_status"] = np.where(
        stratum_ranges["n_municipalities"] <= MIN_MUNICIPALITIES_FOR_SUPPORT - 1,
        INSUFFICIENT_SUPPORT,
        STRATUM_LEVEL,
    )
    stratum_ranges = stratum_ranges.sort_values(
        ["SG_UF_BENEFICIARIO", "category", "age_bucket", "SEXO"]
    )
    # The listing is the union of the two signals: the canonical status plus any draw-poor stratum
    # (fewer than all draws produced it), kept as a diagnostic so reviewers still see strata that
    # few draws support even when their municipality count clears the bar.
    thin_mask = (stratum_ranges["dispersion_status"] == INSUFFICIENT_SUPPORT) | (
        stratum_ranges["n_draws_present"] < N_DRAWS
    )
    thin_strata = stratum_ranges[thin_mask].to_dict(orient="records")

    print("[4/4] writing assets")
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    context = {
        "artifact": "prediction_dispersion_ranges",
        "issue": 177,
        "reference_month": REFERENCE_MONTH,
        "reference_month_iso": REFERENCE_MONTH_ISO,
        "label": "model_dispersion_range",
        "terminology": "dispersion range, not a confidence interval",
        "seed": SEED,
        "n_draws": N_DRAWS,
        "lower_percentile": LOWER_PERCENTILE,
        "upper_percentile": UPPER_PERCENTILE,
        "stratum_keys": BENCHMARK_STRATUM_KEYS,
        "exposure_band_edges": [
            int(edge) if np.isfinite(edge) else "+" for edge in EXPOSURE_BAND_EDGES
        ],
        "min_municipalities_for_support": MIN_MUNICIPALITIES_FOR_SUPPORT,
        "data": {
            "path": str(DATA_PATH.relative_to(REPO)),
            "development_rows": int(len(development)),
            "development_municipalities": int(development[GROUP_COLUMN].nunique()),
            "strata": int(len(stratum_ranges)),
        },
        "draws": {
            "path": str(DRAWS_PATH.relative_to(REPO)),
            "rows": int(len(canonical.draws)),
            "sha256": draws_hash,
        },
        "fallback_range": {
            "low": canonical.fallback_low,
            "high": canonical.fallback_high,
        },
        "stratum_ranges": stratum_ranges.to_dict(orient="records"),
        "thin_strata": thin_strata,
        "coverage": {
            "overall": overall_row,
            "real_evidence": real_overall,
            "by_exposure_band": by_exposure,
            "by_service": by_service,
            "by_dispersion_status": by_status,
            "by_exposure_band_real_evidence": by_exposure_real,
            "by_service_real_evidence": by_service_real,
        },
    }
    JSON_PATH.write_text(
        json.dumps(context, indent=2, allow_nan=False), encoding="utf-8"
    )
    MD_PATH.write_text(render_markdown(context), encoding="utf-8")
    print(f"      wrote {MD_PATH.relative_to(REPO)}")
    print(f"      wrote {JSON_PATH.relative_to(REPO)}")
    print(
        f"done: overall row coverage {overall_row['row_coverage']:.3f} "
        f"(positive-width {overall_row['row_coverage_positive_width']:.3f}), "
        f"exposure-weighted {overall_row['exposure_weighted_coverage']:.3f}"
    )


if __name__ == "__main__":
    main()
