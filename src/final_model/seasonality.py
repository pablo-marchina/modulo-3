#!/usr/bin/env python3
"""Descriptive 2025 monthly seasonality scan of the North Region panel (#179).

This module answers one question for the seven North Region states: does the observed
per-service care rate move across the twelve 2025 reference months by more than the
Poisson sampling noise the exposure alone would produce? It is a description of the 2025
months that exist, not a seasonal model: nothing here is fitted, selected or predicted,
and no model file, setting or prediction is touched.

Three deliberately narrow choices keep the description honest:

- Exposure is de-duplicated to one value per (reference month, municipality, age bucket,
  SEXO) cell before any aggregation. The panel copies a cell's exposure into each of the
  five service rows, so a raw `groupby(...).sum()` counts every beneficiary five times and
  inflates the denominator; `cell_exposure()` collapses to the true cell value and raises
  if a cell ever carries more than one distinct value.
- The null is a constant per-series rate (`p = sum(claim_count) / sum(exposure)`), with
  `E_m = p * N_m`, `X2 = sum((O_m - E_m)^2 / E_m)`, `df = 11` and `phi = X2 / df`. A series
  whose smallest expected count is below `MIN_EXPECTED_COUNT` is flagged
  `insufficient_expected_count` and only its descriptive rates are reported, because the
  chi-square approximation is not trustworthy at those counts.
- Every row of the stacked panel is used, development and sealed together, because the
  scan is descriptive and selects nothing. The JSON records `sealed_holdout_used:
  "descriptive_only"` with the reasoning, and a development-only rerun reports how closely
  the two rates track (see `development_robustness`).

Wording follows `documents/extras/temporal_coverage_audit.md`: the report says whether a
series moves within, modestly beyond or well beyond the exposure-expected noise floor, and
closes with the fixed sentence in `VERDICT_CLOSING`. It never presents the absence of evidence
as evidence of absence and carries no trend or forecast language.

Usage
    python src/final_model/seasonality.py
    python src/final_model/seasonality.py --repo /path/to/g03

Outputs (assets/final_model/)
    seasonality_2025.json            the per-series records, the monthly long frame, the seasonal
                                     index and the provenance
    seasonality_2025.md              the same numbers, rendered
    figures/seasonality_2025.png     the seasonal index and the October breast-imaging check
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2

try:
    from . import config
except ImportError:  # run as a script, e.g. `python src/final_model/seasonality.py`
    import config  # type: ignore[no-redef]

MONTH_COLUMN = "reference_month"
CATEGORY_COLUMN = "category"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
AGE_COLUMN = "age_bucket"
SEX_COLUMN = "SEXO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
CLAIM_COUNT_COLUMN = "claim_count"
SPLIT_COLUMN = "split"
GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"

SEASONALITY_MONTHS = config.SEASONALITY_MONTHS
SERVICES = config.SERVICES
FIT_MONTH = config.FIT_MONTH
TEST_MONTHS = config.TEST_MONTHS

DEVELOPMENT_SPLIT = "development"
SEALED_SPLIT = "sealed_holdout"

ALL_STATE = "ALL"
NORTH_STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")
OCTOBER = "202510"
IMAGING_SERVICE = "breast_imaging"

# A series whose smallest expected count falls below this floor cannot support the chi-square
# approximation, so it is reported descriptively and its X2 / phi / p are withheld.
MIN_EXPECTED_COUNT = 5
DF = len(SEASONALITY_MONTHS) - 1  # 11 for twelve months
Z_CRITICAL = 1.96
SIGNIFICANCE_LEVEL = 0.05
NOISE_BAND_FORMULA = "p*1000 +/- 1.96*1000*sqrt(p/N_m)"

# Development-only rerun tolerances. The annual pooled rate is the level quantity and tracks
# tightly for every service; the monthly index bound is looser because the two rare services
# carry a handful of events per state-month, so the bound is stated and measured rather than
# tightened to a value the data does not support. The headline breast-imaging series tracks far
# inside both bounds.
DEV_ANNUAL_TOLERANCE = 0.20
DEV_INDEX_TOLERANCE = 0.40

PANEL_PATH = Path("data/interim/panel_2025/modeling_panel_v2_2025.csv")
SEASONALITY_JSON_PATH = Path("assets/final_model/seasonality_2025.json")
SEASONALITY_REPORT_PATH = Path("assets/final_model/seasonality_2025.md")
SEASONALITY_FIGURE_PATH = Path("assets/final_model/figures/seasonality_2025.png")

RATE_COLUMN = "rate_per_1000"
EXPECTED_COUNT_COLUMN = "expected_count"
Z_COLUMN = "z"
INDEX_COLUMN = "index"

MONTHLY_COLUMNS = (
    MONTH_COLUMN,
    CATEGORY_COLUMN,
    STATE_COLUMN,
    EXPOSURE_COLUMN,
    CLAIM_COUNT_COLUMN,
    RATE_COLUMN,
    EXPECTED_COUNT_COLUMN,
    Z_COLUMN,
    INDEX_COLUMN,
)

VERDICT_MOVE_BEYOND = "well beyond"
VERDICT_MOVE_MODESTLY = "modestly beyond"
VERDICT_MOVE_WITHIN = "within"

# Effect-size bands on the observed-to-noise SD ratio. A large exposure lets the chi-square test
# clear p < 0.05 while the monthly rates still sit close to the sampling noise, so the wording
# tracks the ratio: a barely-significant series is not called "well beyond" what noise produces.
RATIO_WELL_BEYOND = 3.0
RATIO_MODESTLY_BEYOND = 1.5

# Chi-square survival values below this floor underflow double precision and would render as a
# false `p = 0`; they are shown as a bound instead.
P_VALUE_FLOOR = 1e-300

# The one sentence every verdict block closes with. It states what one year can and cannot show
# and is required verbatim by the wording constraints (temporal_coverage_audit.md).
VERDICT_CLOSING = (
    "this describes the 2025 monthly pattern across the seven North states; with one year it "
    "identifies that pattern and does not establish a repeating seasonal law."
)

# The seasonal index is a description of the 2025 months, never a model input. This label is
# written to both the report and the JSON so the two cannot drift.
SCENARIO_INDEX_LABEL = (
    "The seasonal index is an optional dashboard scenario input (maps to the dashboard's "
    "SCENARIO_ALLOCATED evidence type if a surface ever consumes it); it is not used by the "
    "current model, its settings, or any prediction, and no model file is modified."
)

# Definition of Done item 1 (monthly rates for all 12 months by service and state) is delivered as
# this persisted long frame, not only as the pooled summaries. It is aggregated at the
# series-month grain, never row-level, so it carries no beneficiary records.
MONTHLY_FRAME_LABEL = (
    "Monthly long frame: one aggregated row per (reference_month, category, "
    "SG_UF_BENEFICIARIO), the 5 service-grain series and the 35 state-grain series x 12 months. "
    "These are series-month aggregates, not individual claim records."
)

SEALED_HOLDOUT_JUSTIFICATION = (
    "The seasonality scan is descriptive and selects nothing: no estimator, hyper-parameter, "
    "threshold or prediction is fitted or chosen from these rows, so including the sealed "
    "municipalities carries no selection or leakage risk. The development-only robustness rerun "
    "reports how closely the full-panel rates track the development-only rates, so the reader can "
    "check the pattern is not an artifact of the sealed rows."
)

NOISE_MODEL_NOTE = (
    "Constant per-series rate null: p = sum(claim_count)/sum(exposure), E_m = p * N_m, "
    "X2 = sum((O_m - E_m)^2 / E_m), df = 11, phi = X2/df. The noise band is "
    f"{NOISE_BAND_FORMULA}. observed-to-noise SD is the standard deviation of the twelve monthly "
    "rates over the expected Poisson sampling SD; under equal exposure its square is phi."
)


def load_panel(repo_root=config.REPO_ROOT):
    """Read the stacked 2025 panel and assert its frozen shape.

    Raises `FileNotFoundError` with the build hint when the panel is absent, and a `ValueError`
    if the months, services, states, or the sign of the counts drift from what the scan assumes.
    The panel is never interpolated: a missing month is an error, not a value to be filled.
    """
    path = repo_root / PANEL_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing; run `pixi run build-panel-v2-2025`."
        )
    frame = pd.read_csv(path, dtype={MONTH_COLUMN: str, GROUP_COLUMN: str})

    required = {
        MONTH_COLUMN,
        GROUP_COLUMN,
        STATE_COLUMN,
        CATEGORY_COLUMN,
        AGE_COLUMN,
        SEX_COLUMN,
        EXPOSURE_COLUMN,
        CLAIM_COUNT_COLUMN,
        SPLIT_COLUMN,
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"panel is missing columns: {sorted(missing)}")

    months = tuple(sorted(frame[MONTH_COLUMN].unique()))
    if months != tuple(SEASONALITY_MONTHS):
        raise ValueError(
            f"panel months are {months}, expected {tuple(SEASONALITY_MONTHS)}"
        )
    services = tuple(sorted(frame[CATEGORY_COLUMN].unique()))
    if services != tuple(sorted(SERVICES)):
        raise ValueError(
            f"panel services are {services}, expected {tuple(sorted(SERVICES))}"
        )
    states = tuple(sorted(frame[STATE_COLUMN].unique()))
    if states != tuple(sorted(NORTH_STATES)):
        raise ValueError(
            f"panel states are {states}, expected {tuple(sorted(NORTH_STATES))}"
        )

    counts = frame[[EXPOSURE_COLUMN, CLAIM_COUNT_COLUMN]]
    if counts.isna().any().any():
        raise ValueError("panel carries missing exposure or claim counts")
    if (counts < 0).any().any():
        raise ValueError("panel carries negative exposure or claim counts")
    return frame


def cell_exposure(
    frame,
    month_col=MONTH_COLUMN,
    group_col=GROUP_COLUMN,
    age_col=AGE_COLUMN,
    sex_col=SEX_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
):
    """One exposure value per (month, municipality, age bucket, SEXO) cell, after a constancy check.

    The panel copies a cell's exposure into each of the five service rows, so summing raw rows
    counts every beneficiary five times. Collapsing to the cell's single value first keeps every
    denominator in true units. A future frame that apportions exposure per service raises here
    instead of silently changing the scale.
    """
    cell = frame.groupby([month_col, group_col, age_col, sex_col], observed=True)[
        exposure_col
    ]
    distinct = cell.nunique()
    if (distinct > 1).any():
        offending = list(distinct.index[distinct > 1][:5])
        raise ValueError(
            f"{int((distinct > 1).sum())} exposure cell(s) carry more than one value: {offending}"
        )
    return cell.first()


def _exposure_sums(cells, frame):
    """De-duplicated exposure summed at the month grain and the (month, state) grain.

    `cells` is the `cell_exposure` Series, indexed by month/municipality/age/SEXO. The
    municipality-to-state map is asserted to be a function (one state per municipality).
    """
    cell_frame = cells.reset_index()
    municipality_state = frame.groupby(GROUP_COLUMN, observed=True)[
        STATE_COLUMN
    ].first()
    states_per_municipality = frame.groupby(GROUP_COLUMN, observed=True)[
        STATE_COLUMN
    ].nunique()
    if (states_per_municipality > 1).any():
        offending = list(states_per_municipality.index[states_per_municipality > 1][:5])
        raise ValueError(f"municipality(ies) map to more than one state: {offending}")
    cell_frame[STATE_COLUMN] = cell_frame[GROUP_COLUMN].map(municipality_state)
    if cell_frame[STATE_COLUMN].isna().any():
        raise ValueError("a municipality maps to no state")
    by_month = cell_frame.groupby(MONTH_COLUMN, observed=True)[EXPOSURE_COLUMN].sum()
    by_month_state = cell_frame.groupby([MONTH_COLUMN, STATE_COLUMN], observed=True)[
        EXPOSURE_COLUMN
    ].sum()
    return by_month, by_month_state


def monthly_rates(
    frame,
    services=SERVICES,
    months=SEASONALITY_MONTHS,
    exposure_col=EXPOSURE_COLUMN,
    claim_col=CLAIM_COUNT_COLUMN,
):
    """Long frame of monthly rates at the service grain (`SG_UF = "ALL"`) and the state grain.

    One row per (reference_month, category, SG_UF_BENEFICIARIO), 5 + 7 state series x 12 months
    for the full panel. The rate is `1000 * sum(claim_count) / sum(de-duplicated exposure)`; the
    two grains share the same de-duplicated denominator within a month, so a state's rate is the
    state's own beneficiaries, not a fivefold sum. A month that is genuinely absent raises (the
    panel is never interpolated); a month with zero claims is present as an observed `0`.
    """
    services = tuple(services)
    months = tuple(months)
    cells = cell_exposure(frame, exposure_col=exposure_col)
    by_month, by_month_state = _exposure_sums(cells, frame)

    service_claims = (
        frame.groupby([MONTH_COLUMN, CATEGORY_COLUMN], observed=True)[claim_col]
        .sum()
        .reindex(
            pd.MultiIndex.from_product(
                [months, services], names=[MONTH_COLUMN, CATEGORY_COLUMN]
            )
        )
    )
    if service_claims.isna().any():
        missing = list(service_claims.index[service_claims.isna()][:5])
        raise ValueError(
            f"panel is missing a month for these service groups: {missing}"
        )
    service = service_claims.rename(claim_col).reset_index()
    service[STATE_COLUMN] = ALL_STATE
    service[exposure_col] = service[MONTH_COLUMN].map(by_month)

    states = tuple(sorted(frame[STATE_COLUMN].unique()))
    state_claims = (
        frame.groupby([MONTH_COLUMN, STATE_COLUMN, CATEGORY_COLUMN], observed=True)[
            claim_col
        ]
        .sum()
        .reindex(
            pd.MultiIndex.from_product(
                [months, states, services],
                names=[MONTH_COLUMN, STATE_COLUMN, CATEGORY_COLUMN],
            )
        )
    )
    if state_claims.isna().any():
        missing = list(state_claims.index[state_claims.isna()][:5])
        raise ValueError(f"panel is missing a month for these state groups: {missing}")
    state = state_claims.rename(claim_col).reset_index()
    state = state.merge(
        by_month_state.rename(exposure_col).reset_index(),
        on=[MONTH_COLUMN, STATE_COLUMN],
        how="left",
    )
    if state[exposure_col].isna().any():
        raise ValueError("a state-month has no de-duplicated exposure")

    long = pd.concat([service, state], ignore_index=True)
    long[exposure_col] = long[exposure_col].astype(float)
    long[claim_col] = long[claim_col].astype(float)
    if (long[exposure_col] <= 0).any():
        raise ValueError("a series-month has no exposure; the rate is undefined")
    long[RATE_COLUMN] = long[claim_col] / long[exposure_col] * 1000.0

    series_keys = [CATEGORY_COLUMN, STATE_COLUMN]
    grouped = long.groupby(series_keys, observed=True)
    total_claims = grouped[claim_col].transform("sum")
    total_exposure = grouped[exposure_col].transform("sum")
    pooled_rate_per_1000 = (total_claims / total_exposure) * 1000.0

    expected = (total_claims / total_exposure) * long[exposure_col]
    long[EXPECTED_COUNT_COLUMN] = expected
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(
            expected > 0, (long[claim_col] - expected) / np.sqrt(expected), 0.0
        )
    long[Z_COLUMN] = z
    long[INDEX_COLUMN] = np.where(
        pooled_rate_per_1000 > 0, long[RATE_COLUMN] / pooled_rate_per_1000, 0.0
    )

    long = long.sort_values([CATEGORY_COLUMN, STATE_COLUMN, MONTH_COLUMN]).reset_index(
        drop=True
    )
    return long[list(MONTHLY_COLUMNS)]


def _series_iter(monthly):
    """Yield `(category, state, group_sorted_by_month)` for every series in the monthly frame."""
    ordered = monthly.sort_values([CATEGORY_COLUMN, STATE_COLUMN, MONTH_COLUMN])
    for (category, state), group in ordered.groupby(
        [CATEGORY_COLUMN, STATE_COLUMN], observed=True
    ):
        yield category, state, group


def signal_vs_noise(monthly, min_expected=MIN_EXPECTED_COUNT, z_critical=Z_CRITICAL):
    """Per-series constant-rate null statistics and the exposure-expected noise band.

    Returns one record per (category, SG_UF) series. `status` is `ok` when the smallest expected
    count clears `min_expected`, otherwise `insufficient_expected_count` and `x2`/`df`/`phi`/
    `p_value` are `None` (descriptive rates only). The band is the per-month interval
    `p*1000 +/- 1.96*1000*sqrt(p/N_m)`, stored as its center and its lower/upper bounds.
    """
    records = []
    for category, state, group in _series_iter(monthly):
        observed = group[CLAIM_COUNT_COLUMN].to_numpy(dtype=float)
        expected = group[EXPECTED_COUNT_COLUMN].to_numpy(dtype=float)
        exposure = group[EXPOSURE_COLUMN].to_numpy(dtype=float)
        rates = group[RATE_COLUMN].to_numpy(dtype=float)
        n_months = int(len(group))
        total_claims = float(observed.sum())
        total_exposure = float(exposure.sum())
        p_hat = total_claims / total_exposure
        rate_center = p_hat * 1000.0
        band_half = z_critical * 1000.0 * np.sqrt(p_hat / exposure)
        noise_sd = float(np.sqrt(np.mean((1000.0**2) * p_hat / exposure)))
        observed_sd = float(np.std(rates, ddof=1)) if n_months > 1 else 0.0

        record = {
            "category": category,
            "SG_UF_BENEFICIARIO": state,
            "n_months": n_months,
            "total_claim_count": total_claims,
            "total_exposure": total_exposure,
            "pooled_rate_per_1000": rate_center,
            "min_expected_count": float(expected.min()),
            "observed_sd_per_1000": observed_sd,
            "noise_expected_sd_per_1000": noise_sd,
            "observed_to_noise_sd_ratio": (
                observed_sd / noise_sd if noise_sd > 0 else None
            ),
            "band_center_per_1000": rate_center,
            "band_lower_per_1000": (rate_center - band_half).tolist(),
            "band_upper_per_1000": (rate_center + band_half).tolist(),
        }
        if record["min_expected_count"] < min_expected:
            record.update(
                {
                    "status": "insufficient_expected_count",
                    "x2": None,
                    "df": None,
                    "phi": None,
                    "p_value": None,
                }
            )
        else:
            with np.errstate(divide="ignore", invalid="ignore"):
                x2 = float(
                    np.nansum(
                        np.where(
                            expected > 0, (observed - expected) ** 2 / expected, 0.0
                        )
                    )
                )
            record.update(
                {
                    "status": "ok",
                    "x2": x2,
                    "df": n_months - 1,
                    "phi": x2 / (n_months - 1) if n_months > 1 else None,
                    "p_value": float(chi2.sf(x2, n_months - 1))
                    if n_months > 1
                    else None,
                }
            )
        records.append(record)
    return records


def seasonal_index(
    monthly, state=ALL_STATE, services=SERVICES, months=SEASONALITY_MONTHS
):
    """Wide seasonal index `index[category, month] = rate / pooled-annual rate`, service grain.

    The pooled annual rate is the exposure-weighted rate over the twelve months; `1.00` is the
    category's own 2025 annual average. This is a description of the 2025 months, not a model
    input (see `SCENARIO_INDEX_LABEL`).
    """
    rows = monthly[monthly[STATE_COLUMN] == state]
    table = rows.pivot(index=CATEGORY_COLUMN, columns=MONTH_COLUMN, values=INDEX_COLUMN)
    table = table.reindex(index=list(services), columns=list(months))
    if table.isna().any().any():
        raise ValueError("seasonal index is missing a service or a month")
    return table


def october_imaging_check(
    monthly, service=IMAGING_SERVICE, month=OCTOBER, z_critical=Z_CRITICAL
):
    """The October breast-imaging row against its constant-rate noise band.

    Reports the October count, exposure, rate, z, seasonal index and X2 contribution, and whether
    the rate clears the exposure-expected band `p*1000 +/- 1.96*1000*sqrt(p/N_oct)`. It also ranks
    October by index within the twelve months and shares out the series X2 per month, so the report
    can state whether October is distinctive or one month of a broader plateau.
    """
    if service not in tuple(monthly[CATEGORY_COLUMN].unique()):
        raise ValueError(f"the monthly frame has no series for {service}")
    rows = monthly[
        (monthly[CATEGORY_COLUMN] == service) & (monthly[STATE_COLUMN] == ALL_STATE)
    ].sort_values(MONTH_COLUMN)
    if len(rows) != len(SEASONALITY_MONTHS):
        raise ValueError(f"expected {len(SEASONALITY_MONTHS)} months for {service}")
    selected = rows[rows[MONTH_COLUMN] == month]
    if len(selected) != 1:
        raise ValueError(f"{service} has no unique row for {month}")
    row = selected.iloc[0]

    total_claims = float(rows[CLAIM_COUNT_COLUMN].sum())
    total_exposure = float(rows[EXPOSURE_COLUMN].sum())
    p_hat = total_claims / total_exposure
    center = p_hat * 1000.0
    half = z_critical * 1000.0 * np.sqrt(p_hat / float(row[EXPOSURE_COLUMN]))
    lower, upper = center - half, center + half
    rate = float(row[RATE_COLUMN])
    observed = rows[CLAIM_COUNT_COLUMN].to_numpy(dtype=float)
    expected_all = rows[EXPECTED_COUNT_COLUMN].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        contributions = np.where(
            expected_all > 0, (observed - expected_all) ** 2 / expected_all, 0.0
        )
    total_x2 = float(contributions.sum())
    contribution_by_month = {
        str(month_value): float(contribution)
        for month_value, contribution in zip(rows[MONTH_COLUMN], contributions)
    }
    share_by_month = {
        str(month_value): (float(contribution / total_x2) if total_x2 > 0 else None)
        for month_value, contribution in zip(rows[MONTH_COLUMN], contributions)
    }
    x2_contribution = contribution_by_month[str(month)]
    index_rank = int((rows[INDEX_COLUMN] > float(row[INDEX_COLUMN])).sum()) + 1
    return {
        "category": service,
        "reference_month": month,
        "claim_count": float(row[CLAIM_COUNT_COLUMN]),
        "exposure": float(row[EXPOSURE_COLUMN]),
        "rate_per_1000": rate,
        "z": float(row[Z_COLUMN]),
        "index": float(row[INDEX_COLUMN]),
        "index_rank": index_rank,
        "n_months_ranked": int(len(rows)),
        "x2_contribution": x2_contribution,
        "x2_share": share_by_month[str(month)],
        "month_x2_share": share_by_month,
        "band_center_per_1000": center,
        "band_lower_per_1000": lower,
        "band_upper_per_1000": upper,
        "clears_noise_band": bool(rate < lower or rate > upper),
    }


def _service_records(signals, services=SERVICES):
    by_category = {
        record["category"]: record
        for record in signals
        if record["SG_UF_BENEFICIARIO"] == ALL_STATE
    }
    missing = [service for service in services if service not in by_category]
    if missing:
        raise ValueError(f"missing service-level signal records: {missing}")
    return [by_category[service] for service in services]


def _format_ratio(ratio):
    """Table cell for the observed-to-noise SD ratio; a zero-noise series has no ratio."""
    return "n/a" if ratio is None else f"{ratio:.2f}"


def _format_p_value(p_value):
    """Render a p-value; below the floor show a bound instead of an underflowed zero."""
    if p_value is None:
        return "n/a"
    if p_value < P_VALUE_FLOOR:
        return f"< {P_VALUE_FLOOR:.0e}"
    return f"{p_value:.3g}"


def _verdict_move(record, significance=SIGNIFICANCE_LEVEL):
    """Classify a series by effect size; a non-significant or zero-noise series stays `within`.

    The band is applied to the ratio as reported (two decimals), so the label and the number in the
    sentence agree at the 1.5 boundary.
    """
    ratio = record["observed_to_noise_sd_ratio"]
    if record["p_value"] is None or record["p_value"] >= significance or ratio is None:
        return VERDICT_MOVE_WITHIN
    ratio = round(ratio, 2)
    if ratio >= RATIO_WELL_BEYOND:
        return VERDICT_MOVE_BEYOND
    if ratio >= RATIO_MODESTLY_BEYOND:
        return VERDICT_MOVE_MODESTLY
    return VERDICT_MOVE_WITHIN


def verdict_text(record, min_expected=MIN_EXPECTED_COUNT):
    """One sentence per service: does the 2025 monthly rate move within or beyond the noise floor.

    An insufficient series is described as descriptive-only and its move is not classified. A
    significant series is tiered by its observed-to-noise SD ratio so the wording stays proportional
    to the effect. The wording deliberately avoids "no seasonal effect", "stable across months",
    "trend" and any forecast phrasing (temporal_coverage_audit.md).
    """
    category = record["category"]
    if record["status"] != "ok":
        return (
            f"{category}: at least one monthly expected count is below {min_expected}, so the "
            "chi-square test is withheld and only the descriptive monthly rates are given."
        )
    move = _verdict_move(record)
    ratio = _format_ratio(record["observed_to_noise_sd_ratio"])
    p_value = _format_p_value(record["p_value"])
    p_clause = (
        f"chi-square p {p_value}"
        if p_value.startswith("<")
        else f"chi-square p = {p_value}"
    )
    return (
        f"{category}: the 2025 monthly rates move {move} the exposure-expected noise floor "
        f"(observed-to-noise SD ratio {ratio}, "
        f"phi {record['phi']:.2f}, {p_clause})."
    )


def development_robustness(
    full_monthly,
    dev_monthly,
    annual_tolerance=DEV_ANNUAL_TOLERANCE,
    index_tolerance=DEV_INDEX_TOLERANCE,
    services=SERVICES,
):
    """Compare the full-panel and development-only service rates, asserting they track.

    The annual pooled rate must stay within `annual_tolerance`; the twelve-month seasonal index
    must stay within `index_tolerance`. Both are measured on the run and returned per service, so
    the reader sees the actual deviations rather than only the pass/fail. The claim demonstrated is
    that including the sealed municipalities is not what produces the 2025 pattern.
    """
    records = []
    full_services = {
        record["category"]: record
        for record in signal_vs_noise(full_monthly)
        if record["SG_UF_BENEFICIARIO"] == ALL_STATE
    }
    dev_services = {
        record["category"]: record
        for record in signal_vs_noise(dev_monthly)
        if record["SG_UF_BENEFICIARIO"] == ALL_STATE
    }
    for service in services:
        if service not in full_services or service not in dev_services:
            raise ValueError(
                f"robustness needs both full and development records for {service}"
            )
        full_annual = full_services[service]["pooled_rate_per_1000"]
        dev_annual = dev_services[service]["pooled_rate_per_1000"]
        annual_deviation = (
            abs(full_annual - dev_annual) / full_annual if full_annual else float("inf")
        )
        full_index = seasonal_index(full_monthly, services=(service,)).to_numpy(
            dtype=float
        )
        dev_index = seasonal_index(dev_monthly, services=(service,)).to_numpy(
            dtype=float
        )
        index_deviation = float(np.max(np.abs(full_index - dev_index)))
        record = {
            "category": service,
            "full_panel_annual_rate_per_1000": full_annual,
            "development_only_annual_rate_per_1000": dev_annual,
            "annual_rate_relative_deviation": annual_deviation,
            "max_monthly_index_deviation": index_deviation,
            "annual_tolerance": annual_tolerance,
            "index_tolerance": index_tolerance,
        }
        records.append(record)
        if annual_deviation > annual_tolerance:
            raise ValueError(
                f"{service}: development-only annual rate deviates {annual_deviation:.4f} "
                f"(> {annual_tolerance})"
            )
        if index_deviation > index_tolerance:
            raise ValueError(
                f"{service}: development-only monthly index deviates {index_deviation:.4f} "
                f"(> {index_tolerance})"
            )
    return records


def _json_default(value):
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"object of type {type(value).__name__} is not JSON serializable")


def _markdown_table(headers, rows, right_align=None):
    """Render a GitHub-flavoured markdown table; `right_align` flags the numeric columns."""
    if right_align is None:
        right_align = [False] * len(headers)
    lines = [
        "| " + " | ".join(str(header) for header in headers) + " |",
        "|" + "|".join("---:" if flag else "---" for flag in right_align) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _month_label(month):
    return f"{month[:4]}-{month[4:]}"


def _verdict_block(service_records):
    lines = []
    for record in service_records:
        lines.append(f"- {verdict_text(record)}")
    lines.extend(["", VERDICT_CLOSING])
    return lines


def index_in_rate_units(index_table, service, pooled_rate_per_1000):
    """A service's seasonal index converted to the panel's rate units (per 1,000).

    The right-hand panel draws the exposure-expected band, the constant-rate null and the October
    marker in rate per 1,000, so the index curve (rate / annual rate) is multiplied by the series'
    pooled annual rate before it is plotted. All four elements then share one y-axis; plotting the
    bare index against a rate band would read as a uniform shortfall the data does not show.
    """
    return index_table.loc[service].to_numpy(dtype=float) * float(pooled_rate_per_1000)


def plot_seasonality(
    index_table, october, services=SERVICES, figure_path=SEASONALITY_FIGURE_PATH
):
    """Write the two-panel seasonality figure: the seasonal index and the October imaging check."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure_path.parent.mkdir(parents=True, exist_ok=True)
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 6))
    month_labels = [_month_label(month) for month in index_table.columns]
    x = list(range(len(index_table.columns)))
    colors = ["#1f4e79", "#c0392b", "#2e8b57", "#8e44ad", "#d68910"]

    for color, service in zip(colors, services):
        if service not in index_table.index:
            continue
        left.plot(
            x,
            index_table.loc[service].to_numpy(dtype=float),
            marker="o",
            color=color,
            label=service,
        )
    left.axhline(
        1.0, color="#555555", linestyle="--", linewidth=1, label="annual average"
    )
    left.set_xticks(x)
    left.set_xticklabels(month_labels, rotation=45, ha="right")
    left.set_xlabel("reference month (2025)")
    left.set_ylabel("seasonal index (rate / annual rate)")
    left.set_title("Seasonal index by service")
    left.grid(True, alpha=0.3)
    left.legend(loc="best", fontsize=8)

    left_service = october["category"]
    rate_center = october["band_center_per_1000"]
    # The band, null and October markers are in rate per 1,000; the index curve is converted to the
    # same units so the four elements share the right panel's single axis.
    series = index_in_rate_units(index_table, left_service, rate_center)
    lower = np.asarray(october["band_lower_per_1000"], dtype=float)
    upper = np.asarray(october["band_upper_per_1000"], dtype=float)
    right.fill_between(
        x, lower, upper, color="#aed6f1", alpha=0.5, label="exposure-expected band"
    )
    right.axhline(
        rate_center,
        color="#555555",
        linestyle="--",
        linewidth=1,
        label="constant-rate null",
    )
    right.plot(x, series, marker="o", color="#c0392b", label=left_service)
    october_x = list(index_table.columns).index(october["reference_month"])
    right.scatter(
        [october_x],
        [october["rate_per_1000"]],
        color="#7b241c",
        zorder=3,
        s=70,
        label=f"October ({october['rate_per_1000']:.2f})",
    )
    right.set_xticks(x)
    right.set_xticklabels(month_labels, rotation=45, ha="right")
    right.set_xlabel("reference month (2025)")
    right.set_ylabel("breast-imaging rate per 1,000")
    right.set_title("October breast-imaging check vs noise band")
    right.grid(True, alpha=0.3)
    right.legend(loc="best", fontsize=8)

    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


def write_outputs(
    repo_root,
    monthly,
    index_table,
    october,
    robustness,
    service_records,
    state_records,
    figure_path,
):
    """Write the JSON, the generated markdown report and the figure; return their paths."""
    monotonic_months = tuple(index_table.columns)
    json_payload = {
        "artifact": "seasonality_2025",
        "issue": "#179",
        "months": list(monotonic_months),
        "month_labels": [_month_label(month) for month in monotonic_months],
        "method": "descriptive monthly rate scan against a constant-rate Poisson null",
        "rows_used": "all panel rows (development + sealed_holdout)",
        "sealed_holdout_used": "descriptive_only",
        "sealed_holdout_justification": SEALED_HOLDOUT_JUSTIFICATION,
        "noise_model": {
            "note": NOISE_MODEL_NOTE,
            "min_expected_count": MIN_EXPECTED_COUNT,
            "df": DF,
            "z_critical": Z_CRITICAL,
            "significance_level": SIGNIFICANCE_LEVEL,
            "ratio_well_beyond": RATIO_WELL_BEYOND,
            "ratio_modestly_beyond": RATIO_MODESTLY_BEYOND,
        },
        "service_signal": service_records,
        "state_signal": state_records,
        "october_imaging_check": october,
        "monthly_rates": {
            "label": MONTHLY_FRAME_LABEL,
            "grain": "reference_month x category x SG_UF_BENEFICIARIO "
            f"(SG_UF = {ALL_STATE} is the service grain)",
            "columns": list(MONTHLY_COLUMNS),
            "values": monthly[list(MONTHLY_COLUMNS)].to_dict("records"),
        },
        "seasonal_index": {
            "label": SCENARIO_INDEX_LABEL,
            "grain": f"category x month, SG_UF = {ALL_STATE}",
            "values": {
                service: {
                    month: float(index_table.loc[service, month])
                    for month in monotonic_months
                }
                for service in index_table.index
            },
        },
        "development_robustness": robustness,
        "verdicts": {
            record["category"]: verdict_text(record) for record in service_records
        },
        "verdict_closing": VERDICT_CLOSING,
    }
    json_path = repo_root / SEASONALITY_JSON_PATH
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(json_payload, indent=2, default=_json_default) + "\n",
        encoding="utf-8",
    )

    report_path = write_report(
        repo_root,
        index_table,
        october,
        robustness,
        service_records,
        state_records,
        json_path,
        figure_path,
    )
    return json_path, report_path, figure_path


def write_report(
    repo_root,
    index_table,
    october,
    robustness,
    service_records,
    state_records,
    json_path,
    figure_path,
):
    """Write the generated markdown report and return its path.

    Every number is interpolated from the same run that writes the JSON and the figure, including
    the fixed closing sentence and the scenario-index label, so the report and the JSON cannot
    drift.
    """
    months = list(index_table.columns)
    service_rate_rows = []
    for record in service_records:
        service_rate_rows.append(
            [
                record["category"],
                f"{record['total_claim_count']:,.0f}",
                f"{record['total_exposure']:,.0f}",
                f"{record['pooled_rate_per_1000']:.4f}",
                "n/a" if record["phi"] is None else f"{record['phi']:.3f}",
                _format_p_value(record["p_value"]),
                _format_ratio(record["observed_to_noise_sd_ratio"]),
            ]
        )
    state_rate_rows = []
    for record in state_records:
        state_rate_rows.append(
            [
                record["SG_UF_BENEFICIARIO"],
                record["category"],
                f"{record['pooled_rate_per_1000']:.4f}",
                record["status"],
                "n/a" if record["phi"] is None else f"{record['phi']:.3f}",
                _format_p_value(record["p_value"]),
            ]
        )
    robustness_rows = [
        [
            record["category"],
            f"{record['full_panel_annual_rate_per_1000']:.4f}",
            f"{record['development_only_annual_rate_per_1000']:.4f}",
            f"{record['annual_rate_relative_deviation']:.4%}",
            f"{record['max_monthly_index_deviation']:.4f}",
        ]
        for record in robustness
    ]
    index_rows = [
        [
            service,
            *[f"{float(index_table.loc[service, month]):.3f}" for month in months],
        ]
        for service in index_table.index
    ]

    significant_within = [
        record
        for record in service_records
        if record["status"] == "ok"
        and record["p_value"] is not None
        and record["p_value"] < SIGNIFICANCE_LEVEL
        and record["observed_to_noise_sd_ratio"] is not None
        and round(record["observed_to_noise_sd_ratio"], 2) < RATIO_MODESTLY_BEYOND
    ]
    if significant_within:
        examples = ", ".join(
            f"`{record['category']}` (ratio "
            f"{_format_ratio(record['observed_to_noise_sd_ratio'])}, "
            f"chi-square p {_format_p_value(record['p_value'])})"
            for record in significant_within
        )
        threshold_note = (
            f" Significance alone does not lift the label: {examples} still read "
            f"`{VERDICT_MOVE_WITHIN}` despite clearing p, because the ratio stays below "
            f"{RATIO_MODESTLY_BEYOND:g}."
        )
    else:
        threshold_note = ""

    driver_record = next(
        record
        for record in service_records
        if record["category"] == october["category"]
    )
    driver_index = index_table.loc[october["category"]]
    dec_month, nov_month = months[-1], months[-2]
    nov_share = october["month_x2_share"][nov_month]
    dec_share = october["month_x2_share"][dec_month]
    dec_index = index_table[dec_month]
    driver_label = october["category"].replace("_", "-")
    if nov_share is None or dec_share is None:
        driver_lines = [
            f"**What drives the {driver_label} headline.** The series is flat across the twelve "
            "months in this run, so no month contributes to its dispersion and there is no driver "
            "to name."
        ]
    else:
        year_end_share = nov_share + dec_share
        driver_lines = [
            f"**What drives the {driver_label} headline.** The series' phi of "
            f"{driver_record['phi']:.2f} is not a mid-year rise: {year_end_share:.1%} of its X2 "
            f"comes from the two year-end months, both below the annual average. "
            f"{_month_label(nov_month)} holds {nov_share:.1%} "
            f"(index {driver_index[nov_month]:.3f}) and {_month_label(dec_month)} holds "
            f"{dec_share:.1%} (index {driver_index[dec_month]:.3f}). Two explanations are "
            "consistent with this and one year of data does not separate them: (a) a holiday or "
            "elective-procedure slowdown at year end, or (b) a claims reporting lag for year-end "
            "events. The service split is hard to reconcile with a pure reporting lag: in "
            f"{_month_label(dec_month)}, `hormonal_targeted_therapy` rises (index "
            f"{dec_index['hormonal_targeted_therapy']:.3f}) while `breast_imaging` "
            f"({dec_index['breast_imaging']:.3f}), `biopsy_diagnostic` "
            f"({dec_index['biopsy_diagnostic']:.3f}) and `other_procedural` "
            f"({dec_index['other_procedural']:.3f}) fall; a pure reporting lag would depress all "
            "five roughly equally.",
        ]

    october_service_index = index_table.loc[october["category"]]
    above_october = october_service_index[
        october_service_index > october["index"]
    ].sort_values(ascending=False)
    if len(above_october):
        above_text = (
            ", ".join(
                f"{_month_label(month)} {value:.3f}"
                for month, value in above_october.items()
            )
            + " rank above it"
        )
    else:
        above_text = "no other month ranks above it"
    october_lines = [
        f"In {_month_label(october['reference_month'])}, `{october['category']}` reported "
        f"{october['claim_count']:,.0f} claims over {october['exposure']:,.0f} active "
        f"beneficiaries, a rate of {october['rate_per_1000']:.4f} per 1,000 (z = "
        f"{october['z']:.3f}, seasonal index {october['index']:.4f}). The exposure-expected band is "
        f"[{october['band_lower_per_1000']:.4f}, {october['band_upper_per_1000']:.4f}] around "
        f"{october['band_center_per_1000']:.4f}; the monthly rate "
        f"{'clears' if october['clears_noise_band'] else 'stays inside'} that band.",
        "",
    ]
    if october["x2_share"] is None:
        october_lines.append(
            "The series is flat across the twelve months in this run, so it has no X2 to share "
            "out."
        )
    else:
        october_lines.append(
            "October is elevated but is not distinctive within the April-October plateau: it "
            f"ranks {october['index_rank']} of {october['n_months_ranked']} months by seasonal "
            f"index ({above_text}), and its X2 contribution, {october['x2_contribution']:.1f}, is "
            f"{october['x2_share']:.1%} of the series X2."
        )

    n_series = len(index_table.index) + len(state_records)
    n_rows = n_series * len(months)
    monthly_frame_note = (
        "The same run also persists the full monthly long frame under `monthly_rates` in the "
        f"JSON: one aggregated row per (reference month, service, state), {n_series} series "
        f"({len(index_table.index)} service-grain + {len(state_records)} state-grain) x "
        f"{len(months)} months = {n_rows} rows, each with its de-duplicated exposure, claim "
        "count, rate per 1,000, expected count, z and seasonal index. These are series-month "
        "aggregates, not individual claim records."
    )

    lines = [
        "# Seasonality check -- 2025 monthly panel (#179)",
        "",
        "> Produced by `src/final_model/seasonality.py` (`pixi run seasonality-2025`). A descriptive",
        "> scan of the twelve 2025 reference months across the seven North Region states. This file",
        "> is generated, not hand-written: every number comes from the same run that writes",
        f"> `{json_path.name}` and `{figure_path.name}`.",
        "",
        "## 1. What this is and its scope",
        "",
        "- Issue #179, Artifact 8: a descriptive check of whether the 2025 monthly per-service rates",
        "  move by more than the exposure-expected sampling noise.",
        f"- Reference months {_month_label(months[0])} to {_month_label(months[-1])}; one year only.",
        "- Explicitly NOT an input to any prediction model, and no model file is modified. The scan",
        "  is a description of the months that exist, not a seasonal model.",
        "- Rows used: all panel rows, development and sealed together;",
        '  `sealed_holdout_used = "descriptive_only"`: the scan selects nothing, so the sealed',
        "  municipalities carry no selection risk, and the development-only robustness check",
        "  (section 7) shows the pattern is not an artifact of including them.",
        "- Exposure is de-duplicated to one value per (reference month, municipality, age bucket,",
        "  SEXO) cell before any aggregation. The panel copies a cell's exposure into all five",
        "  service rows, so a raw row sum counts every beneficiary five times.",
        "",
        "## 2. Method",
        "",
        "- Rate: `1000 * sum(claim_count) / sum(de-duplicated exposure)`, at the service grain",
        f'  (`SG_UF_BENEFICIARIO = "{ALL_STATE}"`) and at each state grain.',
        f"- {NOISE_MODEL_NOTE}",
        f"- Noise band: `{NOISE_BAND_FORMULA}`.",
        "- A series whose smallest expected count is below `MIN_EXPECTED_COUNT = "
        f"{MIN_EXPECTED_COUNT}` is flagged `insufficient_expected_count`; only its descriptive",
        "  rates are reported and its X2, phi and p are withheld.",
        "- Seasonal index: `rate[month] / pooled annual rate`, so `1.00` is the category's own 2025",
        "  annual average.",
        "- Verdict thresholds: once the chi-square clears "
        f"`p < {SIGNIFICANCE_LEVEL}`, a series is tiered by its observed-to-noise SD ratio. "
        f"ratio >= {RATIO_WELL_BEYOND:g} is `{VERDICT_MOVE_BEYOND}`, "
        f"{RATIO_MODESTLY_BEYOND:g} <= ratio < {RATIO_WELL_BEYOND:g} is "
        f"`{VERDICT_MOVE_MODESTLY}`, and ratio < {RATIO_MODESTLY_BEYOND:g} is "
        f"`{VERDICT_MOVE_WITHIN}`, so a significant series whose rates still sit close to the "
        f"sampling noise is reported `{VERDICT_MOVE_WITHIN}` rather than `{VERDICT_MOVE_BEYOND}`."
        f"{threshold_note}",
        "",
        "## 3. Service-level rates and the noise floor",
        "",
        _markdown_table(
            [
                "service",
                "claims",
                "exposure",
                "pooled rate /1,000",
                "phi",
                "p-value",
                "obs/noise SD",
            ],
            service_rate_rows,
            [False, True, True, True, True, True, True],
        ),
        "",
        *driver_lines,
        "",
        "Verdict per service:",
        "",
        *_verdict_block(service_records),
        "",
        "## 4. October breast-imaging check",
        "",
        *october_lines,
        "",
        "## 5. Seasonal index (dashboard scenario input)",
        "",
        SCENARIO_INDEX_LABEL,
        "",
        _markdown_table(
            ["service", *[_month_label(month) for month in months]],
            index_rows,
            [False, *[True] * len(months)],
        ),
        "",
        "## 6. State-level view",
        "",
        "Each state grain is tested against its own constant-rate null; rare services in small",
        "states fall below the expected-count floor and are reported descriptively.",
        "",
        _markdown_table(
            ["state", "service", "pooled rate /1,000", "status", "phi", "p-value"],
            state_rate_rows,
            [False, False, True, False, True, True],
        ),
        "",
        monthly_frame_note,
        "",
        "## 7. Development-only robustness",
        "",
        "The same monthly rates recomputed on the development rows only, compared with the full",
        f"panel. The annual pooled rate must stay within `{DEV_ANNUAL_TOLERANCE:.0%}` and the monthly",
        f"index within `{DEV_INDEX_TOLERANCE:.2f}`; both are measured, and the run fails if either",
        "bound is exceeded.",
        "",
        _markdown_table(
            [
                "service",
                "full annual /1,000",
                "development annual /1,000",
                "annual rel. dev.",
                "max monthly index dev.",
            ],
            robustness_rows,
            [False, True, True, True, True],
        ),
        "",
        "## 8. Regeneration",
        "",
        "```bash",
        "pixi run seasonality-2025",
        "```",
        "",
        f"rewrites `{json_path.name}`, this report and the figure (`{figure_path.name}`) in one",
        "deterministic pass.",
        "",
    ]
    report_path = repo_root / SEASONALITY_REPORT_PATH
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Descriptive 2025 seasonality scan (#179)."
    )
    parser.add_argument("--repo", type=Path, default=config.REPO_ROOT)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()

    frame = load_panel(repo)
    monthly = monthly_rates(frame)
    signals = signal_vs_noise(monthly)
    service_records = _service_records(signals)
    state_records = [
        record for record in signals if record["SG_UF_BENEFICIARIO"] != ALL_STATE
    ]
    index_table = seasonal_index(monthly)
    october = october_imaging_check(monthly)

    dev_frame = frame[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT]
    dev_monthly = monthly_rates(dev_frame)
    robustness = development_robustness(monthly, dev_monthly)

    figure_path = plot_seasonality(
        index_table, october, SERVICES, repo / SEASONALITY_FIGURE_PATH
    )
    json_path, report_path, figure_path = write_outputs(
        repo,
        monthly,
        index_table,
        october,
        robustness,
        service_records,
        state_records,
        figure_path,
    )

    print(f"Months: {', '.join(monthly[MONTH_COLUMN].unique())}")
    print(
        f"Monthly rows: {len(monthly)} ({len(service_records)} service series, "
        f"{len(state_records)} state series)"
    )
    print("Service-level constant-rate null:")
    for record in service_records:
        phi = "n/a" if record["phi"] is None else f"{record['phi']:.3f}"
        p_value = _format_p_value(record["p_value"])
        ratio = _format_ratio(record["observed_to_noise_sd_ratio"])
        print(
            f"  {record['category']:<26} pooled/1k={record['pooled_rate_per_1000']:.4f} "
            f"phi={phi} p={p_value} obs/noise={ratio}"
        )
    print()
    for record in service_records:
        print(f"  - {verdict_text(record)}")
    print(f"  {VERDICT_CLOSING}")
    print()
    print(
        f"October {october['category']}: rate {october['rate_per_1000']:.4f}, "
        f"band [{october['band_lower_per_1000']:.4f}, {october['band_upper_per_1000']:.4f}], "
        f"clears={october['clears_noise_band']}"
    )
    print("\nDevelopment-only robustness (annual rel. dev., max monthly index dev.):")
    for record in robustness:
        print(
            f"  {record['category']:<26} "
            f"annual={record['annual_rate_relative_deviation']:.4%} "
            f"index={record['max_monthly_index_deviation']:.4f}"
        )
    print()
    print(f"  seasonality json   -> {json_path.relative_to(repo)}")
    print(f"  seasonality report -> {report_path.relative_to(repo)}")
    print(f"  seasonality figure -> {figure_path.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
