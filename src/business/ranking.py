#!/usr/bin/env python3
"""Per-service opportunity ranking (#236): municipalities, plans and (locally) providers.

Rank, inside each of the five modeled services, where expected potential is concentrated. Three
rankings are produced and they are never mixed into one table:

    municipality   one row per (service, municipality)              ranked across the North
    plan           one row per (service, operator, plan)            ranked across the North
    provider       one row per (service, municipality, provider)    ranked inside one municipality

Nothing is fitted, refit or rescored here. Every number is an aggregate of evidence that already
exists: the frozen model's prediction base (`scripts/build_prediction_base.py`), the plan x city
post-stratification (#206) and the partner network's declared provider shares (#207). The frozen
model and the prediction base are read-only inputs; this module opens them and writes nothing back.

No composite cross-service score
--------------------------------
Every ranking row belongs to exactly one service, and the ranking, the cumulative share and the
Pareto flag are all computed inside that service. There is deliberately no column that folds a
municipality's five services into one number, and `assert_no_composite_cross_service_score` fails
the run if one ever appears. Two independent reasons:

- the services are not commensurable. One `breast_imaging` event and one `radiotherapy` event are
  different clinical and commercial objects, and July's expected totals differ by three orders of
  magnitude (25,094 against 132), so any unweighted sum is a `breast_imaging` ranking wearing a
  composite's name;
- exposure is repeated across the five services in the prediction base, because the same
  beneficiaries are at risk for each of them. Summing exposure across services would count the
  same people five times, which is also why `exposure_active_beneficiaries` is only ever summed
  inside one service here.

Ranking by expected potential, not by gap
-----------------------------------------
The ranking key is `expected_events`, the sum of the model's `predicted_expected_events`. The
benchmark gap rides along as context and never orders the ranking: the gap is
`observed - expected`, so ranking on it would rank municipalities by how far their July claims sat
from the model, which is a data-quality and access question rather than a measure of potential.

Observed values appear only where the grain matches
---------------------------------------------------
`data/interim/modeling_dataset_v2_202507.csv`, the only source of observed claims, is aggregated at
municipality x service x age bucket x sex and carries no plan or provider axis. Observed counts
therefore aggregate up to the municipality ranking and to nothing else:

- `municipality` -- observed carried. Summing observed claims over the age and sex rows of one
  municipality and one service stays inside the grain the claims were measured at;
- `plan` -- observed empty. The plan layer is a post-stratification of municipality potential
  (`plan_behavior_modeled=false`, `shared_rate_within_profile`): every plan in a profile inherits
  its municipality's rate, so there is no measured plan-level claim count to report;
- `provider` -- observed empty. The provider layer is an allocation of plan x city potential by the
  partner's declared market share, which is a scenario, not a measurement.

Every observed-derived field follows the observed value it comes from, the benchmark gap included:
a gap is `observed - expected`, so where there is no observed value there is no gap, and
`dispersion_covers_observed_rows_share` is empty for the same reason. `observed_grain_match` and
`observed_omitted_reason` state this on the row itself, so an empty cell reads as "not measurable
at this grain" rather than as data that went missing.

One consequence worth stating: because a ranked row reports a sum or a ratio of the base's
per-row measurements rather than a single measurement, its `observed_evidence_type` is
`OBSERVED_DERIVED` and not the `OBSERVED` the prediction base carries per row. Both are declared
values in `scoring.EVIDENCE_TYPES`.

Why providers are ranked locally only
-------------------------------------
The #207 network semantics gate grades the partner export **BLOCK**: 3,323 of 139,853 plan cells
(2.4%) declare a provider share at all. A region-wide provider ordering built on that would be an
ordering of which cells happen to be declared, not of where provider potential is. So the provider
ranking is local in two senses, both enforced here:

- it is computed inside each (service, municipality) scope and never across municipalities, so
  `cumulative_potential_pct` is a share of that one municipality's declared potential;
- it is built only from cells whose share is actually declared, it is labelled
  `SCENARIO_ALLOCATED`, it carries the gate verdict on every row, and it is written only to the
  Git-ignored PARTNER_CONFIDENTIAL tree. `CD_CNES` identifiers only ever leave this module as
  identifiers: `build` renders the provider CSV and runs `assert_no_provider_names` over that
  exact text, so a name from `NM_ESTABELECIMENTO_SAUDE` fails the whole build before any file is
  written, instead of failing a write that two completed writes already precede.

How the dispersion range is aggregated
--------------------------------------
`src/final_model/uncertainty.py` gives a *model dispersion range* per benchmark stratum -- the 5th
and 95th percentile of the stratum rate over 200 municipality-resampled refits. It is a dispersion
range, not a confidence interval, and `dispersion_label` repeats that wording on every row.

An entity's range is the comonotone sum of its rows' ranges: each row's bound is turned into events
(`bound / 1000 * exposure`) and summed, which assumes every stratum sits at its bound at once
(perfect positive dependence). It is not a recomputed percentile of entity totals; computing one
would mean re-deriving the 200 draws at a new grain, which is modelling work this card excludes.
Read the entity range as the total under that assumption, not as a 5th-to-95th percentile of it.

For the plan and provider layers the prediction base carries no range, because the
post-stratification only returns `scoring.CONTRACT_COLUMNS`. The range is joined on the benchmark
stratum (state x service x age bucket x sex) from the base's sealed-holdout rows, which are the one
population scored by the development-fit draws rather than by a fold-specific refit, and so carry
the canonical development-fit range an operational row inherits. A stratum absent from the sealed
rows gets no range and raises `dispersion_range_unavailable` rather than borrowing a fold's.

Note on the name `is_top_80pct_pareto`
--------------------------------------
This is the 80/20 concentration flag: the shortest prefix of the ranking whose cumulative expected
potential reaches 80%. It is not the dominance frontier that
`dashboard/backend/app/routers/rankings.py` exposes as `pareto`, which flags rows no other row
beats on both rate and exposure. The two answer different questions and the names are kept
distinct on purpose.

Outputs
    outputs/business/ranking_municipality_202507.csv   per (service, municipality)  (*.csv, ignored)
    outputs/business/ranking_plan_202507.csv           per (service, plan)          (*.csv, ignored)
    data/interim/network/ranking_provider_202507.csv   per (service, municipality, provider),
                                                       PARTNER_CONFIDENTIAL, identifiers only
    assets/business/ranking_summary_202507.md          committed summary, counts and ids only,
                                                       written only on a full build

The committed summary describes all three layers, so a partial run (`--skip-plans`,
`--skip-providers`) leaves it alone rather than rewriting it with "Not built in this run."
sections and leaving the working tree dirty. `--summary-out <path>` writes one anywhere.

Usage
    pixi run rank-potential
    pixi run rank-potential --skip-plans --skip-providers    # no summary; see above
    pixi run rank-potential --skip-providers --summary-out /tmp/partial.md
    python src/business/ranking.py --selfcheck
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

# `scoring.py` lives in src/final_model/ and imports src/evaluation/ on its own sys.path; add its
# directory so `import scoring` resolves exactly as the notebook, the scripts and #206 do.
_FINAL_MODEL_DIR = str(Path(__file__).resolve().parents[1] / "final_model")
if _FINAL_MODEL_DIR not in sys.path:
    sys.path.insert(0, _FINAL_MODEL_DIR)
import scoring  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

REFERENCE_MONTH = "202507"

SERVICES = (
    "breast_imaging",
    "biopsy_diagnostic",
    "radiotherapy",
    "hormonal_targeted_therapy",
    "other_procedural",
)

# Input paths (relative to --repo). All three are Git-ignored; the plan and provider inputs are
# produced by `pixi run post-stratify-plan` and `pixi run extract-network`.
PREDICTION_BASE_REL = Path("outputs") / f"prediction_base_{REFERENCE_MONTH}.csv"
PLAN_ROWS_REL = Path("outputs") / "business" / f"post_stratified_plan_city_{REFERENCE_MONTH}.csv"
NETWORK_REL = Path("data") / "interim" / "network" / f"market_share_network_{REFERENCE_MONTH}.csv"
NETWORK_GATES_REL = Path("assets") / "data_quality" / f"network_gates_{REFERENCE_MONTH}.json"

# Output paths (relative to --repo). The CSVs are Git-ignored by `*.csv`; the provider ranking is
# additionally kept under the PARTNER_CONFIDENTIAL tree and never committed in any form.
MUNICIPALITY_OUT_REL = Path("outputs") / "business" / f"ranking_municipality_{REFERENCE_MONTH}.csv"
PLAN_OUT_REL = Path("outputs") / "business" / f"ranking_plan_{REFERENCE_MONTH}.csv"
PROVIDER_OUT_REL = Path("data") / "interim" / "network" / f"ranking_provider_{REFERENCE_MONTH}.csv"
SUMMARY_OUT_REL = Path("assets") / "business" / f"ranking_summary_{REFERENCE_MONTH}.md"

ENTITY_MUNICIPALITY = "municipality"
ENTITY_PLAN = "plan"
ENTITY_PROVIDER = "provider"
ENTITY_TYPES = (ENTITY_MUNICIPALITY, ENTITY_PLAN, ENTITY_PROVIDER)

# The scope each ranking is computed inside. `cumulative_potential_pct` is a share of its scope's
# total and reaches 100% at the scope's last entity.
SCOPE_SERVICE = "service"
SCOPE_SERVICE_MUNICIPALITY = "service+municipality"
SCOPE_COLUMNS = {
    ENTITY_MUNICIPALITY: ("service",),
    ENTITY_PLAN: ("service",),
    ENTITY_PROVIDER: ("service", "scope_municipality_code"),
}
SCOPE_LABELS = {
    ENTITY_MUNICIPALITY: SCOPE_SERVICE,
    ENTITY_PLAN: SCOPE_SERVICE,
    ENTITY_PROVIDER: SCOPE_SERVICE_MUNICIPALITY,
}

# The ranking key, and the 80/20 concentration threshold. Frozen: a different threshold asks a
# different question, it is not a tuning knob.
RANKING_KEY = "expected_events"
PARETO_THRESHOLD_PCT = 80.0
# Cumulative percentages are compared at this tolerance, so float drift in a cumulative sum over
# hundreds of entities cannot move an entity in or out of the Pareto prefix.
CUMULATIVE_ATOL = 1e-6

RATE_SCALE = 1000.0

# Entity types at whose grain an observed claim count is a measurement. The modeling dataset is
# aggregated at municipality x service x age x sex, so this is the municipality and nothing else.
OBSERVED_GRAIN_ENTITIES = frozenset({ENTITY_MUNICIPALITY})
# Columns that are an observed measurement or are derived from one. They are populated only for an
# entity type in OBSERVED_GRAIN_ENTITIES and are empty everywhere else.
OBSERVED_COLUMNS = (
    "observed_claim_count",
    "observed_rate_per_1000",
    "observed_evidence_type",
    "utilization_benchmark_gap_events",
    "utilization_benchmark_gap_rate_per_1000",
    "dispersion_covers_observed_rows_share",
)
# The subset of those columns that is a rate, or a difference of rates. An entity with no
# beneficiaries has a valid observed count (zero claims among zero people) but no rate to report,
# so these are required on-grain only where exposure is positive. The rest are always required.
OBSERVED_RATE_COLUMNS = (
    "observed_rate_per_1000",
    "utilization_benchmark_gap_rate_per_1000",
)
OBSERVED_OMITTED_REASON = {
    ENTITY_PLAN: (
        "no observed claim count at plan grain: the modeling dataset carries no plan axis and the "
        "plan layer is post-stratified from a municipality-level rate (plan_behavior_modeled=false)"
    ),
    ENTITY_PROVIDER: (
        "no observed claim count at provider grain: the modeling dataset carries no provider axis "
        "and the provider layer is a declared-share allocation (SCENARIO_ALLOCATED)"
    ),
}

# A ranked row reports a sum or a ratio of the base's per-row OBSERVED measurements, not a single
# measurement, which is what `scoring.EVIDENCE_TYPES` calls OBSERVED_DERIVED.
OBSERVED_AGGREGATE_EVIDENCE = "OBSERVED_DERIVED"
# The uncertainty module requires the wording "range" wherever the bounds are shown.
DISPERSION_LABEL = "model_dispersion_range"

# Dispersion statuses, worst last, so an entity takes the worst status among its rows.
DISPERSION_STATUS_SEVERITY = {"stratum": 0, "overall_fallback": 1, "insufficient_support": 2}

# Quality flags raised into the pipe-joined `quality_flags` column.
FLAG_OUT_OF_SUPPORT = "out_of_support"
FLAG_FALLBACK_TABLE_MEAN = "fallback_table_mean"
FLAG_DISPERSION_INSUFFICIENT = "dispersion_insufficient_support"
FLAG_DISPERSION_UNAVAILABLE = "dispersion_range_unavailable"
FLAG_OBSERVED_OUTSIDE_RANGE = "observed_outside_dispersion_range"
FLAG_OBSERVED_NOT_MEASURABLE = "observed_not_measurable_at_this_grain"
FLAG_MISSING_CENSUS_KEY = "missing_census_key"
FLAG_INCOMPLETE_DECLARED_SHARE = "incomplete_declared_share"
FLAG_NETWORK_GATE_BLOCK = "network_semantics_gate_block"
FLAG_ZERO_POTENTIAL = "zero_expected_potential"

# A column name may not read as a score that spans services. Checked against every output column.
FORBIDDEN_COLUMN_SUBSTRINGS = (
    "composite",
    "across_service",
    "all_service",
    "cross_service",
    "overall_score",
    "total_score",
    "priority_score",
    "opportunity_score",
)

# Column names in the prediction base and in the #206 plan rows.
BASE_STRATUM_KEYS = ("state", "service", "age_bucket", "sex")
PLAN_STRATUM_KEYS = ("SG_UF", "category", "age_bucket", "SEXO")
PLAN_KEY = ("CD_OPERADORA", "CD_PLANO")
PROVIDER_CELL_KEYS = ("CD_OPERADORA", "CD_PLANO", "CD_MUNICIPIO")
PROVIDER_ID_COLUMN = "CD_CNES"
PROVIDER_NAME_COLUMN = "NM_ESTABELECIMENTO_SAUDE"
SHARE_RAW_COLUMN = "MARKET_SHARE_PCT_RAW"
# A declared share must clear this before the cell counts as declared, matching the tolerance the
# #207 semantics gate measures `zero_share_cells` against.
SHARE_DECLARED_ATOL = 1e-9
# How far below the whole a cell's declared shares may sit before `incomplete_declared_share` is
# raised. Read from the committed #207 threshold file so this module calls a cell complete exactly
# when the semantics gate counts it among its `full_share_cells`, rather than inventing a second,
# stricter definition of "fully declared".
GATES_CONFIG_REL = Path("config") / "gates_v2.json"
DEFAULT_SHARE_SUM_TOLERANCE = 0.01

OUTPUT_COLUMNS = [
    # identity and scope
    "reference_month",
    "service",
    "entity_type",
    "ranking_scope",
    "scope_municipality_code",
    "entity_id",
    "entity_label",
    "state",
    "rank",
    # expected potential: the ranking key and its concentration
    "expected_events",
    "expected_rate_per_1000",
    "exposure_active_beneficiaries",
    "cumulative_potential_pct",
    "is_top_80pct_pareto",
    # observed, only where the grain matches
    "observed_grain_match",
    "observed_claim_count",
    "observed_rate_per_1000",
    "observed_evidence_type",
    "observed_omitted_reason",
    # the benchmark gap, observed - expected, so it follows observed
    "utilization_benchmark_gap_events",
    "utilization_benchmark_gap_rate_per_1000",
    # the dispersion range
    "dispersion_low_events",
    "dispersion_high_events",
    "dispersion_low_rate_per_1000",
    "dispersion_high_rate_per_1000",
    "dispersion_status",
    "dispersion_label",
    # evidence
    "expected_evidence_type",
    "prediction_origin",
    # quality flags
    "quality_flags",
    "n_rows",
    "out_of_support_rows",
    "out_of_support_events_share",
    "fallback_table_mean_events_share",
    "dispersion_insufficient_support_events_share",
    "dispersion_range_missing_events_share",
    "dispersion_covers_observed_rows_share",
    "training_support_n_min",
    "segment_label",
    "post_stratification_assumption",
    "missing_key_events_share",
    "declared_share_sum",
    "network_gate_verdict",
    # provenance
    "model_id",
    "model_version",
]

# How many entities per service the committed markdown summary shows.
SUMMARY_TOP_N = 10
# A service whose ranked potential leans at least this heavily on the table-mean fallback gets a
# caveat line at the top of the summary, and that line names at most this many entities.
CAVEAT_POTENTIAL_SHARE = 0.25
CAVEAT_NAMED_ENTITIES = 3


class RankingInputError(FileNotFoundError):
    """Raised when a required input is missing, naming the command that produces it."""


def _single_value(series: pd.Series, multi: str = "MIXED"):
    """The one distinct non-null value in `series`; `multi` when several, NA when none."""
    values = pd.unique(series.dropna())
    if len(values) == 1:
        return values[0]
    if len(values) == 0:
        return pd.NA
    return multi


def _share_of(numerator, denominator) -> float:
    """`sum(numerator) / denominator`, or 0.0 when there is nothing to divide by."""
    total = float(denominator)
    if not np.isfinite(total) or total <= 0:
        return 0.0
    return float(np.nansum(numerator) / total)


def _normalize_identifier(series: pd.Series) -> pd.Series:
    """Identifiers as clean strings, matching the pipeline's and #206's normalizer.

    The #207 extraction does not pin `CD_CNES` to a string dtype, so pandas types that column as a
    float and writes it as `2515458.0`. Stripping the trailing `.0` here keeps a provider
    identifier an identifier; it invents no cross-source mapping, exactly as the pipeline's
    `normalize_identifier` does for the municipality, operator and plan keys.
    """
    text = series.astype("string").str.strip()
    text = text.str.replace(r"\.0$", "", regex=True)
    return text.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})


def load_share_sum_tolerance(repo: Path = REPO_ROOT) -> float:
    """The #207 `share_sum_tolerance`, so a cell counts as fully declared on the gate's terms."""
    path = Path(repo) / GATES_CONFIG_REL
    if not path.exists():
        return DEFAULT_SHARE_SUM_TOLERANCE
    config = json.loads(path.read_text(encoding="utf-8"))
    return float(
        config.get("network_semantics", {}).get("share_sum_tolerance", DEFAULT_SHARE_SUM_TOLERANCE)
    )


def _worst_dispersion_status(series: pd.Series):
    """The worst declared status among `series`; NA when no row carries a declared one."""
    present = [value for value in pd.unique(series.dropna()) if value in DISPERSION_STATUS_SEVERITY]
    if not present:
        return pd.NA
    return max(present, key=lambda status: DISPERSION_STATUS_SEVERITY[status])


# ---------------------------------------------------------------------------------------------
# The ranking core, shared by all three entity types.
# ---------------------------------------------------------------------------------------------


def assert_source_events_are_finite(frame: pd.DataFrame, columns, source: str) -> None:
    """Refuse a non-finite or negative event count in a *source* row, before it is aggregated.

    `add_ranking_columns` makes the same check, but it makes it on entity totals, and an entity
    total is a groupby sum: a groupby sum skips NaN. One damaged source row is therefore absorbed
    into a quieter total rather than refused -- the entity is ranked on its remaining rows, the
    cumulative share still ends at a tidy 100%, and `assert_potential_is_conserved` still agrees,
    because the source total it compares against skips the same NaN. A negative row is absorbed
    the same way, netting against its neighbours inside the entity. Both are silent losses, so
    they are refused at the grain they happen at, which is here.
    """
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
        bad = ~np.isfinite(values) | (values < 0)
        if bad.any():
            positions = np.flatnonzero(bad)[:5].tolist()
            raise ValueError(
                f"{source}: {int(bad.sum())} row(s) carry a non-finite or negative {column!r} "
                f"(first at row position(s) {positions}); refusing to aggregate, because a "
                "groupby sum skips such a row and would hide the loss inside a total that still "
                "looks complete"
            )


def add_ranking_columns(
    frame: pd.DataFrame,
    scope_columns,
    key: str = RANKING_KEY,
    tie_break=("entity_id",),
) -> pd.DataFrame:
    """Order by expected potential inside each scope and add rank, cumulative share and Pareto.

    `rank` is 1-based inside each scope, ordered by `key` descending with `tie_break` ascending so
    two entities carrying identical potential still get a stable, reproducible order.

    `cumulative_potential_pct` is the running share of the scope's total potential, in percent.
    The scope's last entity is pinned to exactly 100.0: the running sum and the scope total are
    both floating-point sums of the same values in a different order, so they can disagree in the
    last bits, and a ranking that ended at 99.9999999 would read as a bug. The pin is asserted to
    move the value by no more than `CUMULATIVE_ATOL` first, so a real arithmetic error still fails.

    `is_top_80pct_pareto` marks the shortest prefix of the scope whose cumulative potential reaches
    `PARETO_THRESHOLD_PCT`. An entity is in that prefix when the cumulative *before* it is still
    below the threshold, which includes the one entity that carries the ranking across 80% and
    excludes everything after it. A scope whose total potential is zero has no concentration to
    describe: its cumulative share is left empty and nothing is flagged.
    """
    scope_columns = list(scope_columns)
    tie_break = [column for column in tie_break if column in frame.columns]
    if not frame.empty:
        # A null or infinite potential would be skipped by `sum` and `cumsum` alike, so the scope
        # would still end at a tidy 100% while silently excluding the row. Refuse it instead:
        # `scoring.predict` already guarantees finite non-negative events upstream, so a
        # non-finite value here means the input was damaged between there and here.
        potential = pd.to_numeric(frame[key], errors="coerce").to_numpy(dtype=float)
        bad = ~np.isfinite(potential) | (potential < 0)
        if bad.any():
            raise ValueError(
                f"{int(bad.sum())} entity/entities carry a non-finite or negative {key}; refusing "
                "to rank, because such a row would be dropped from the cumulative share without "
                "changing the 100% it ends at"
            )
    if frame.empty:
        out = frame.copy()
        out["rank"] = pd.Series(dtype="int64")
        out["cumulative_potential_pct"] = pd.Series(dtype="float64")
        out["is_top_80pct_pareto"] = pd.Series(dtype="bool")
        return out

    ordered = frame.sort_values(
        [*scope_columns, key, *tie_break],
        ascending=[True] * len(scope_columns) + [False] + [True] * len(tie_break),
        kind="mergesort",
    ).reset_index(drop=True)

    grouped = ordered.groupby(scope_columns, sort=False, dropna=False)
    ordered["rank"] = (grouped.cumcount() + 1).to_numpy()
    total = grouped[key].transform("sum").to_numpy(dtype=float)
    running = grouped[key].cumsum().to_numpy(dtype=float)
    values = ordered[key].to_numpy(dtype=float)

    scored = total > 0
    safe_total = np.where(scored, total, 1.0)
    cumulative = np.where(scored, running / safe_total * 100.0, np.nan)
    # The cumulative share before this entity: what the prefix above it already accounts for.
    preceding = np.where(scored, (running - values) / safe_total * 100.0, np.nan)

    size = grouped[key].transform("size").to_numpy()
    is_last = ordered["rank"].to_numpy() == size
    pin = is_last & scored
    if pin.any():
        drift = np.abs(cumulative[pin] - 100.0)
        if np.any(drift > CUMULATIVE_ATOL):
            raise ValueError(
                "a scope's cumulative potential did not reach 100% at its last entity: worst "
                f"drift {float(drift.max()):.3e} exceeds {CUMULATIVE_ATOL:.0e}; the cumulative sum "
                "and the scope total disagree by more than floating-point noise"
            )
        cumulative[pin] = 100.0

    ordered["cumulative_potential_pct"] = cumulative
    ordered["is_top_80pct_pareto"] = scored & (preceding < PARETO_THRESHOLD_PCT - CUMULATIVE_ATOL)
    return ordered


def finalize(
    frame: pd.DataFrame,
    entity_type: str,
    share_sum_tolerance: float = DEFAULT_SHARE_SUM_TOLERANCE,
) -> pd.DataFrame:
    """Fill the fixed output schema, blank every observed column off-grain, and raise the flags."""
    out = frame.copy()
    out["reference_month"] = REFERENCE_MONTH
    out["entity_type"] = entity_type
    out["ranking_scope"] = SCOPE_LABELS[entity_type]
    out["dispersion_label"] = DISPERSION_LABEL

    for column in OUTPUT_COLUMNS:
        if column not in out.columns:
            out[column] = pd.NA

    exposure = pd.to_numeric(
        out["exposure_active_beneficiaries"], errors="coerce"
    ).to_numpy(dtype=float)
    positive = exposure > 0
    safe_exposure = np.where(positive, exposure, 1.0)
    for events_column, rate_column in (
        ("expected_events", "expected_rate_per_1000"),
        ("dispersion_low_events", "dispersion_low_rate_per_1000"),
        ("dispersion_high_events", "dispersion_high_rate_per_1000"),
    ):
        events = pd.to_numeric(out[events_column], errors="coerce").to_numpy(dtype=float)
        out[rate_column] = np.where(positive, events / safe_exposure * RATE_SCALE, np.nan)

    if entity_type in OBSERVED_GRAIN_ENTITIES:
        out["observed_evidence_type"] = OBSERVED_AGGREGATE_EVIDENCE
        out["observed_omitted_reason"] = pd.NA
        observed = pd.to_numeric(out["observed_claim_count"], errors="coerce").to_numpy(dtype=float)
        expected = pd.to_numeric(out["expected_events"], errors="coerce").to_numpy(dtype=float)
        observed_rate = np.where(positive, observed / safe_exposure * RATE_SCALE, np.nan)
        out["observed_rate_per_1000"] = observed_rate
        out["utilization_benchmark_gap_events"] = observed - expected
        # Rates do not add, so the entity's rate gap is rebuilt from the entity's own two rates
        # rather than summed from the per-row gaps.
        expected_rate = pd.to_numeric(
            out["expected_rate_per_1000"], errors="coerce"
        ).to_numpy(dtype=float)
        out["utilization_benchmark_gap_rate_per_1000"] = observed_rate - expected_rate
    else:
        # Not "missing data": there is no measurement at this grain to report. Every observed and
        # observed-derived column is emptied here, in one place, so no later edit can leak one in.
        for column in OBSERVED_COLUMNS:
            out[column] = pd.NA
        out["observed_omitted_reason"] = OBSERVED_OMITTED_REASON[entity_type]
    out["observed_grain_match"] = entity_type in OBSERVED_GRAIN_ENTITIES

    out["quality_flags"] = _render_flags(out, entity_type, share_sum_tolerance)
    return out[OUTPUT_COLUMNS].reset_index(drop=True)


def _render_flags(frame: pd.DataFrame, entity_type: str, share_sum_tolerance: float) -> pd.Series:
    """The pipe-joined quality flags for each row, in a fixed order."""

    def numeric(column):
        return pd.to_numeric(frame[column], errors="coerce").fillna(0.0).to_numpy(dtype=float)

    def boolean(column, value):
        return frame[column].astype("object").eq(value).fillna(False).to_numpy(dtype=bool)

    conditions = [
        (FLAG_ZERO_POTENTIAL, numeric("expected_events") <= 0),
        (FLAG_OUT_OF_SUPPORT, numeric("out_of_support_rows") > 0),
        (FLAG_FALLBACK_TABLE_MEAN, numeric("fallback_table_mean_events_share") > 0),
        (
            FLAG_DISPERSION_INSUFFICIENT,
            boolean("dispersion_status", "insufficient_support")
            | (numeric("dispersion_insufficient_support_events_share") > 0),
        ),
        (FLAG_DISPERSION_UNAVAILABLE, numeric("dispersion_range_missing_events_share") > 0),
        (FLAG_MISSING_CENSUS_KEY, numeric("missing_key_events_share") > 0),
    ]
    if entity_type in OBSERVED_GRAIN_ENTITIES:
        observed = numeric("observed_claim_count")
        low = pd.to_numeric(frame["dispersion_low_events"], errors="coerce").to_numpy(dtype=float)
        high = pd.to_numeric(frame["dispersion_high_events"], errors="coerce").to_numpy(dtype=float)
        has_range = np.isfinite(low) & np.isfinite(high)
        with np.errstate(invalid="ignore"):
            outside = has_range & ((observed < low) | (observed > high))
        conditions.append((FLAG_OBSERVED_OUTSIDE_RANGE, outside))
    else:
        conditions.append((FLAG_OBSERVED_NOT_MEASURABLE, np.ones(len(frame), dtype=bool)))
    if entity_type == ENTITY_PROVIDER:
        declared = pd.to_numeric(frame["declared_share_sum"], errors="coerce").to_numpy(dtype=float)
        with np.errstate(invalid="ignore"):
            incomplete = np.isfinite(declared) & (declared < 1.0 - share_sum_tolerance)
        conditions.append((FLAG_INCOMPLETE_DECLARED_SHARE, incomplete))
        conditions.append((FLAG_NETWORK_GATE_BLOCK, boolean("network_gate_verdict", "BLOCK")))

    raised = [[] for _ in range(len(frame))]
    for flag, mask in conditions:
        for position in np.flatnonzero(np.asarray(mask, dtype=bool)):
            raised[position].append(flag)
    return pd.Series(["|".join(flags) for flags in raised], index=frame.index, dtype="object")


# ---------------------------------------------------------------------------------------------
# The municipality ranking: the one grain at which observed values are measurements.
# ---------------------------------------------------------------------------------------------


def rank_municipalities(base: pd.DataFrame) -> pd.DataFrame:
    """Rank municipalities inside each service, carrying their observed July values.

    `base` is the prediction base, one row per (period, municipality, state, service, age, sex).
    Aggregating over age and sex stays inside the grain the claims were measured at, so the
    observed count, the observed rate and the benchmark gap are all reported here.
    """
    required = [
        "municipality_code", "municipality_name", "state", "service",
        "exposure_active_beneficiaries", "observed_claim_count", "predicted_expected_events",
        "dispersion_low_rate_per_1000", "dispersion_high_rate_per_1000", "dispersion_status",
        "dispersion_covers_observed", "prediction_origin", "training_support_n",
        "fallback_level", "out_of_support_flag", "segment_label", "predicted_evidence_type",
    ]
    missing = [column for column in required if column not in base.columns]
    if missing:
        raise KeyError(f"rank_municipalities: prediction base is missing columns {missing}")
    # Both columns are summed over the municipality's rows, and both would lose a damaged row
    # silently: the expected total is the ranking key, the observed total is the benchmark gap.
    assert_source_events_are_finite(
        base, ("predicted_expected_events", "observed_claim_count"), "prediction base"
    )

    frame = base.copy()
    exposure = frame["exposure_active_beneficiaries"].to_numpy(dtype=float)
    low_rate = frame["dispersion_low_rate_per_1000"].to_numpy(dtype=float)
    high_rate = frame["dispersion_high_rate_per_1000"].to_numpy(dtype=float)
    frame["_low_events"] = low_rate / RATE_SCALE * exposure
    frame["_high_events"] = high_rate / RATE_SCALE * exposure
    frame["_table_mean_events"] = np.where(
        frame["fallback_level"].to_numpy() == scoring.FALLBACK_TABLE_MEAN,
        frame["predicted_expected_events"].to_numpy(dtype=float),
        0.0,
    )
    frame["_insufficient_events"] = np.where(
        frame["dispersion_status"].to_numpy() == "insufficient_support",
        frame["predicted_expected_events"].to_numpy(dtype=float),
        0.0,
    )

    rows = []
    grouped = frame.groupby(["service", "municipality_code"], sort=False, dropna=False)
    for (service, municipality), group in grouped:
        expected = float(group["predicted_expected_events"].sum())
        rows.append(
            {
                "service": service,
                "entity_id": str(municipality),
                "entity_label": _single_value(group["municipality_name"]),
                "state": _single_value(group["state"]),
                "expected_events": expected,
                "exposure_active_beneficiaries": float(
                    group["exposure_active_beneficiaries"].sum()
                ),
                "observed_claim_count": float(group["observed_claim_count"].sum()),
                "dispersion_low_events": float(group["_low_events"].sum()),
                "dispersion_high_events": float(group["_high_events"].sum()),
                "dispersion_status": _worst_dispersion_status(group["dispersion_status"]),
                "dispersion_covers_observed_rows_share": float(
                    group["dispersion_covers_observed"].astype(bool).mean()
                ),
                "expected_evidence_type": _single_value(group["predicted_evidence_type"]),
                # Folds are municipality-grouped, so one municipality sits in one split; MIXED
                # would mean the base broke that guarantee and is worth seeing on the row.
                "prediction_origin": _single_value(group["prediction_origin"]),
                "n_rows": int(len(group)),
                "out_of_support_rows": int(group["out_of_support_flag"].astype(bool).sum()),
                "out_of_support_events_share": _share_of(
                    group["predicted_expected_events"].to_numpy(dtype=float)[
                        group["out_of_support_flag"].astype(bool).to_numpy()
                    ],
                    expected,
                ),
                "fallback_table_mean_events_share": _share_of(
                    group["_table_mean_events"], expected
                ),
                "dispersion_insufficient_support_events_share": _share_of(
                    group["_insufficient_events"], expected
                ),
                "dispersion_range_missing_events_share": _share_of(
                    np.where(
                        ~np.isfinite(group["_low_events"].to_numpy(dtype=float)),
                        group["predicted_expected_events"].to_numpy(dtype=float),
                        0.0,
                    ),
                    expected,
                ),
                "training_support_n_min": int(group["training_support_n"].min()),
                "segment_label": _single_value(group["segment_label"]),
                "model_id": _single_value(group["model_id"]) if "model_id" in group else pd.NA,
                "model_version": (
                    _single_value(group["model_version"]) if "model_version" in group else pd.NA
                ),
            }
        )

    ranked = add_ranking_columns(pd.DataFrame(rows), SCOPE_COLUMNS[ENTITY_MUNICIPALITY])
    return finalize(ranked, ENTITY_MUNICIPALITY)


# ---------------------------------------------------------------------------------------------
# The canonical stratum dispersion range, for the layers the base does not carry one for.
# ---------------------------------------------------------------------------------------------


def canonical_stratum_dispersion(base: pd.DataFrame) -> pd.DataFrame:
    """The development-fit dispersion range per benchmark stratum, read off the sealed rows.

    A development row's range is rebuilt from its own fold's training municipalities, so the base
    holds up to one range per fold per stratum and no single one of them applies to an operational
    row. A sealed-holdout row's range comes from the development-fit draws, which is exactly the
    range a row scored by the development table inherits -- what the post-stratified plan rows and
    the provider allocation are. Those rows are therefore the canonical source here.

    Returns one row per stratum. A stratum the sealed rows never cover is simply absent, and the
    caller raises `dispersion_range_unavailable` for it rather than borrowing another fold's range.
    """
    sealed = base.loc[base["split"] == "sealed_holdout"]
    if sealed.empty:
        raise ValueError(
            "the prediction base carries no sealed_holdout rows, so there is no development-fit "
            "dispersion range to attach to the plan and provider layers"
        )
    keys = list(BASE_STRATUM_KEYS)
    columns = ["dispersion_low_rate_per_1000", "dispersion_high_rate_per_1000", "dispersion_status"]
    spread = sealed.groupby(keys, sort=False)[columns].nunique()
    conflicting = spread.loc[(spread > 1).any(axis=1)]
    if len(conflicting):
        raise ValueError(
            f"{len(conflicting)} benchmark stratum/strata carry more than one sealed dispersion "
            f"range, so the canonical range is ambiguous: {conflicting.index[:5].tolist()}"
        )
    canonical = sealed.drop_duplicates(subset=keys)[[*keys, *columns]].reset_index(drop=True)
    return canonical.rename(
        columns={
            "dispersion_low_rate_per_1000": "_stratum_low_rate",
            "dispersion_high_rate_per_1000": "_stratum_high_rate",
            "dispersion_status": "_stratum_dispersion_status",
        }
    )


def attach_stratum_dispersion(
    rows: pd.DataFrame, canonical: pd.DataFrame, exposure_column: str
) -> pd.DataFrame:
    """Join the canonical stratum range onto plan-grain rows and turn it into events.

    The join is on the benchmark stratum under the plan rows' own column names. A row whose
    stratum is absent keeps a null range, which the caller reports as
    `dispersion_range_missing_events_share`.
    """
    renames = dict(zip(PLAN_STRATUM_KEYS, BASE_STRATUM_KEYS))
    keyed = rows.rename(columns=renames)
    merged = keyed.merge(canonical, how="left", on=list(BASE_STRATUM_KEYS), validate="many_to_one")
    exposure = merged[exposure_column].to_numpy(dtype=float)
    low_rate = merged["_stratum_low_rate"].to_numpy(dtype=float)
    high_rate = merged["_stratum_high_rate"].to_numpy(dtype=float)
    merged["_low_events"] = low_rate / RATE_SCALE * exposure
    merged["_high_events"] = high_rate / RATE_SCALE * exposure
    return merged.rename(columns={value: key for key, value in renames.items()})


# ---------------------------------------------------------------------------------------------
# The plan ranking: post-stratified, so no observed value is reportable.
# ---------------------------------------------------------------------------------------------


def rank_plans(plan_rows: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    """Rank plans inside each service, aggregating each plan over the municipalities it covers.

    `plan_rows` is the #206 plan x city post-stratification. It carries no observed claim count by
    construction -- a plan inherits its profile's rate -- so every observed and observed-derived
    column is left empty and `observed_omitted_reason` says why.
    """
    exposure_column = "QT_BENEFICIARIO_ATIVO"
    required = [*PLAN_KEY, *PLAN_STRATUM_KEYS, exposure_column, "predicted_expected_events",
                "fallback_level", "out_of_support_flag", "evidence_type", "prediction_origin"]
    missing = [column for column in required if column not in plan_rows.columns]
    if missing:
        raise KeyError(f"rank_plans: plan rows are missing columns {missing}")
    assert_source_events_are_finite(
        plan_rows, ("predicted_expected_events",), "post-stratified plan rows"
    )

    frame = attach_stratum_dispersion(
        plan_rows.copy(), canonical_stratum_dispersion(base), exposure_column
    )
    events = frame["predicted_expected_events"].to_numpy(dtype=float)
    frame["_table_mean_events"] = np.where(
        frame["fallback_level"].to_numpy() == scoring.FALLBACK_TABLE_MEAN, events, 0.0
    )
    frame["_insufficient_events"] = np.where(
        frame["_stratum_dispersion_status"].to_numpy() == "insufficient_support", events, 0.0
    )
    frame["_missing_range_events"] = np.where(
        ~np.isfinite(frame["_low_events"].to_numpy(dtype=float)), events, 0.0
    )
    if "missing_key_reasons" in frame.columns:
        reasons = frame["missing_key_reasons"].fillna("").astype(str).to_numpy()
        frame["_missing_key_events"] = np.where(reasons != "", events, 0.0)
    else:
        frame["_missing_key_events"] = 0.0

    rows = []
    for (service, operator, plan), group in frame.groupby(
        ["category", *PLAN_KEY], sort=False, dropna=False
    ):
        expected = float(group["predicted_expected_events"].sum())
        rows.append(
            {
                "service": service,
                # Identifiers only: #206 never reads an operator or plan name into its frame.
                "entity_id": f"{operator}/{plan}",
                "entity_label": pd.NA,
                "state": _single_value(group["SG_UF"], multi="MULTI"),
                "expected_events": expected,
                "exposure_active_beneficiaries": float(group[exposure_column].sum()),
                "dispersion_low_events": float(np.nansum(group["_low_events"])),
                "dispersion_high_events": float(np.nansum(group["_high_events"])),
                "dispersion_status": _worst_dispersion_status(group["_stratum_dispersion_status"]),
                "expected_evidence_type": _single_value(group["evidence_type"]),
                "prediction_origin": _single_value(group["prediction_origin"]),
                "n_rows": int(len(group)),
                "out_of_support_rows": int(group["out_of_support_flag"].astype(bool).sum()),
                "out_of_support_events_share": _share_of(
                    group["predicted_expected_events"].to_numpy(dtype=float)[
                        group["out_of_support_flag"].astype(bool).to_numpy()
                    ],
                    expected,
                ),
                "fallback_table_mean_events_share": _share_of(
                    group["_table_mean_events"], expected
                ),
                "dispersion_insufficient_support_events_share": _share_of(
                    group["_insufficient_events"], expected
                ),
                "dispersion_range_missing_events_share": _share_of(
                    group["_missing_range_events"], expected
                ),
                "missing_key_events_share": _share_of(group["_missing_key_events"], expected),
                "post_stratification_assumption": _single_value(
                    group["post_stratification_assumption"]
                ) if "post_stratification_assumption" in group else pd.NA,
                "training_support_n_min": int(group["training_support_n"].min())
                if "training_support_n" in group else pd.NA,
                "model_version": (
                    _single_value(group["model_version"]) if "model_version" in group else pd.NA
                ),
            }
        )

    ranked = add_ranking_columns(pd.DataFrame(rows), SCOPE_COLUMNS[ENTITY_PLAN])
    return finalize(ranked, ENTITY_PLAN)


# ---------------------------------------------------------------------------------------------
# The provider ranking: local to one municipality, declared shares only, never committed.
# ---------------------------------------------------------------------------------------------


def declared_provider_shares(network: pd.DataFrame) -> pd.DataFrame:
    """The providers that actually declare a share, as fractions, deduplicated per cell.

    Reproduces the #207 semantics gate exactly: `MARKET_SHARE_PCT_RAW / 100`, and one row per
    (operator, plan, municipality, provider) because the export repeats every plan row -- summing
    the repeats would count a provider as many times as it appears. Cells whose shares are all zero
    are dropped here: they are the 97.6% the gate counts as undeclared, and they carry no
    information to rank on.
    """
    missing = [column for column in [*PROVIDER_CELL_KEYS, PROVIDER_ID_COLUMN, SHARE_RAW_COLUMN]
               if column not in network.columns]
    if missing:
        raise KeyError(f"declared_provider_shares: network is missing columns {missing}")

    frame = network.copy()
    for column in [*PROVIDER_CELL_KEYS, PROVIDER_ID_COLUMN]:
        frame[column] = _normalize_identifier(frame[column])
    frame = frame.loc[frame["CD_PLANO"].notna() & frame[PROVIDER_ID_COLUMN].notna()]
    frame["_share"] = frame[SHARE_RAW_COLUMN].astype(float) / 100.0
    provider_key = [*PROVIDER_CELL_KEYS, PROVIDER_ID_COLUMN]
    frame = frame.drop_duplicates(subset=provider_key, keep="first")
    frame = frame.loc[frame["_share"] > SHARE_DECLARED_ATOL]
    cell_sum = frame.groupby(list(PROVIDER_CELL_KEYS))["_share"].transform("sum")
    frame["_declared_share_sum"] = cell_sum
    return frame[[*provider_key, "_share", "_declared_share_sum"]].reset_index(drop=True)


def rank_providers(
    plan_rows: pd.DataFrame,
    network: pd.DataFrame,
    base: pd.DataFrame,
    gate_verdict: str = "UNKNOWN",
    share_sum_tolerance: float = DEFAULT_SHARE_SUM_TOLERANCE,
) -> pd.DataFrame:
    """Rank providers inside each (service, municipality), from declared shares only.

    The allocation is `plan x city expected events * declared share`, which is a scenario and is
    labelled `SCENARIO_ALLOCATED`, never a prediction. Exposure is allocated by the same factor,
    so a provider's implied rate equals its plan's rate by construction and says nothing new.

    This ranking is local by design (see the module docstring): the scope is one municipality, so
    `cumulative_potential_pct` is a share of that municipality's declared potential and no
    region-wide provider ordering is implied or produced.
    """
    exposure_column = "QT_BENEFICIARIO_ATIVO"
    # The allocated events are a multiple of these, so a damaged cell would be lost here too.
    assert_source_events_are_finite(
        plan_rows, ("predicted_expected_events",), "post-stratified plan rows"
    )
    shares = declared_provider_shares(network)
    plan_cells = plan_rows.copy()
    plan_cells = attach_stratum_dispersion(
        plan_cells, canonical_stratum_dispersion(base), exposure_column
    )

    cell_columns = ["category", "CD_MUNICIPIO", *PLAN_KEY, exposure_column,
                    "predicted_expected_events", "_low_events", "_high_events",
                    "_stratum_dispersion_status", "fallback_level", "out_of_support_flag"]
    merged = plan_cells[cell_columns].merge(
        shares, how="inner", on=list(PROVIDER_CELL_KEYS), validate="many_to_many"
    )
    if merged.empty:
        return finalize(
            add_ranking_columns(
                pd.DataFrame(
                    columns=["service", "scope_municipality_code", "entity_id", RANKING_KEY]
                ),
                SCOPE_COLUMNS[ENTITY_PROVIDER],
            ),
            ENTITY_PROVIDER,
            share_sum_tolerance,
        )

    share = merged["_share"].to_numpy(dtype=float)
    events = merged["predicted_expected_events"].to_numpy(dtype=float) * share
    merged["_allocated_events"] = events
    merged["_allocated_exposure"] = merged[exposure_column].to_numpy(dtype=float) * share
    merged["_allocated_low"] = merged["_low_events"].to_numpy(dtype=float) * share
    merged["_allocated_high"] = merged["_high_events"].to_numpy(dtype=float) * share
    merged["_table_mean_events"] = np.where(
        merged["fallback_level"].to_numpy() == scoring.FALLBACK_TABLE_MEAN, events, 0.0
    )
    merged["_insufficient_events"] = np.where(
        merged["_stratum_dispersion_status"].to_numpy() == "insufficient_support", events, 0.0
    )
    merged["_missing_range_events"] = np.where(
        ~np.isfinite(merged["_allocated_low"].to_numpy(dtype=float)), events, 0.0
    )

    rows = []
    for (service, municipality, provider), group in merged.groupby(
        ["category", "CD_MUNICIPIO", PROVIDER_ID_COLUMN], sort=False, dropna=False
    ):
        expected = float(group["_allocated_events"].sum())
        rows.append(
            {
                "service": service,
                "scope_municipality_code": str(municipality),
                # CD_CNES only. The provider name column is never carried into this frame, and
                # `build` re-checks the rendered output before anything at all is written.
                "entity_id": str(provider),
                "entity_label": pd.NA,
                "expected_events": expected,
                "exposure_active_beneficiaries": float(group["_allocated_exposure"].sum()),
                "dispersion_low_events": float(np.nansum(group["_allocated_low"])),
                "dispersion_high_events": float(np.nansum(group["_allocated_high"])),
                "dispersion_status": _worst_dispersion_status(group["_stratum_dispersion_status"]),
                "expected_evidence_type": "SCENARIO_ALLOCATED",
                "prediction_origin": "OPERATIONAL",
                "n_rows": int(len(group)),
                "out_of_support_rows": int(group["out_of_support_flag"].astype(bool).sum()),
                "out_of_support_events_share": _share_of(
                    group["_allocated_events"].to_numpy(dtype=float)[
                        group["out_of_support_flag"].astype(bool).to_numpy()
                    ],
                    expected,
                ),
                "fallback_table_mean_events_share": _share_of(
                    group["_table_mean_events"], expected
                ),
                "dispersion_insufficient_support_events_share": _share_of(
                    group["_insufficient_events"], expected
                ),
                "dispersion_range_missing_events_share": _share_of(
                    group["_missing_range_events"], expected
                ),
                # The exposure-weighted declared share of the cells this provider was allocated
                # from: below 1 means the plan's provider universe is only partly declared.
                "declared_share_sum": float(
                    np.average(
                        group["_declared_share_sum"].to_numpy(dtype=float),
                        weights=group["_allocated_events"].to_numpy(dtype=float),
                    )
                ) if expected > 0 else float(group["_declared_share_sum"].mean()),
                "network_gate_verdict": gate_verdict,
            }
        )

    ranked = add_ranking_columns(pd.DataFrame(rows), SCOPE_COLUMNS[ENTITY_PROVIDER])
    return finalize(ranked, ENTITY_PROVIDER, share_sum_tolerance)


# ---------------------------------------------------------------------------------------------
# Gates. Every one of these runs on every build and aborts it; nothing is written on a failure.
# ---------------------------------------------------------------------------------------------


def assert_no_composite_cross_service_score(frames) -> None:
    """Refuse any output that scores an entity across more than one service.

    Three things are checked, because the ban has to hold structurally rather than by convention:

    1.  every row names exactly one service, and that service is one of the five modeled ones --
        so no row can be an "all services" bucket wearing a service column;
    2.  an entity appears at most once inside a scope, so no row is a second, rolled-up copy of
        an entity that already has per-service rows;
    3.  no column name reads as a cross-service score (`FORBIDDEN_COLUMN_SUBSTRINGS`), which is
        what would be needed to smuggle one in beside a legitimate per-service column.
    """
    for entity_type, frame in frames.items():
        if frame is None or frame.empty:
            continue
        for column in frame.columns:
            lowered = column.lower()
            for banned in FORBIDDEN_COLUMN_SUBSTRINGS:
                if banned in lowered:
                    raise ValueError(
                        f"{entity_type} ranking carries column {column!r}, which reads as a "
                        f"composite cross-service score (matched {banned!r})"
                    )
        if frame["service"].isna().any():
            raise ValueError(
                f"{entity_type} ranking has {int(frame['service'].isna().sum())} row(s) with no "
                "service"
            )
        unknown = sorted(set(frame["service"].dropna()) - set(SERVICES))
        if unknown:
            raise ValueError(
                f"{entity_type} ranking carries service value(s) {unknown} that are not one of the "
                "five modeled services; a pooled or 'all services' bucket is a composite score"
            )
        keys = [*SCOPE_COLUMNS[entity_type], "entity_id"]
        duplicated = frame.duplicated(subset=keys, keep=False)
        if duplicated.any():
            raise ValueError(
                f"{entity_type} ranking repeats {int(duplicated.sum())} row(s) for the same "
                f"{keys}; an entity ranked once per scope cannot also carry a rolled-up row"
            )


def assert_observed_grain_discipline(frames) -> None:
    """Observed and observed-derived columns are populated only where the grain matches."""
    for entity_type, frame in frames.items():
        if frame is None or frame.empty:
            continue
        on_grain = entity_type in OBSERVED_GRAIN_ENTITIES
        if not frame["observed_grain_match"].astype(bool).eq(on_grain).all():
            raise ValueError(
                f"{entity_type} ranking disagrees with its own observed_grain_match flag"
            )
        exposure = pd.to_numeric(
            frame["exposure_active_beneficiaries"], errors="coerce"
        ).fillna(0.0)
        has_denominator = (exposure > 0).to_numpy()
        for column in OBSERVED_COLUMNS:
            populated = frame[column].notna()
            if on_grain:
                # A rate needs a denominator; a count does not.
                required = (
                    has_denominator
                    if column in OBSERVED_RATE_COLUMNS
                    else np.ones(len(frame), dtype=bool)
                )
                unmet = required & ~populated.to_numpy()
                if unmet.any():
                    raise ValueError(
                        f"{entity_type} ranking is at the observed grain but {column!r} is "
                        f"empty on {int(unmet.sum())} row(s) with the exposure to support it"
                    )
            if not on_grain and populated.any():
                raise ValueError(
                    f"{entity_type} ranking is not at the observed grain, so {column!r} must be "
                    f"empty, but {int(populated.sum())} row(s) carry a value"
                )
        if on_grain and frame["observed_omitted_reason"].notna().any():
            raise ValueError(
                f"{entity_type} ranking carries an omission reason for observed values it does "
                "report"
            )
        if not on_grain and frame["observed_omitted_reason"].isna().any():
            raise ValueError(
                f"{entity_type} ranking omits observed values without saying why on every row"
            )
        if not on_grain:
            continue

        def as_float(column, frame=frame):
            return pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)

        # The gap's sign convention is the prediction base's own (`observed - predicted`) and the
        # segmentation profile's. Nothing downstream would notice it silently inverted, so it is
        # checked here rather than only in the unit tests.
        observed = as_float("observed_claim_count")
        expected = as_float("expected_events")
        gap = as_float("utilization_benchmark_gap_events")
        if not np.allclose(gap, observed - expected, rtol=1e-9, atol=1e-6):
            raise ValueError(
                f"{entity_type} ranking: utilization_benchmark_gap_events is not "
                "observed_claim_count - expected_events"
            )
        observed_rate = as_float("observed_rate_per_1000")
        expected_rate = as_float("expected_rate_per_1000")
        rate_gap = as_float("utilization_benchmark_gap_rate_per_1000")
        rated = has_denominator
        rebuilt_rate_gap = (observed_rate - expected_rate)[rated]
        if not np.allclose(rate_gap[rated], rebuilt_rate_gap, rtol=1e-9, atol=1e-6):
            raise ValueError(
                f"{entity_type} ranking: utilization_benchmark_gap_rate_per_1000 is not "
                "observed_rate_per_1000 - expected_rate_per_1000"
            )


def assert_ranking_integrity(frames) -> None:
    """Ranks, cumulative shares and the Pareto flag are consistent inside every scope."""
    for entity_type, frame in frames.items():
        if frame is None or frame.empty:
            continue
        scope = list(SCOPE_COLUMNS[entity_type])
        for scope_key, group in frame.groupby(scope, sort=False, dropna=False):
            ordered = group.sort_values("rank")
            ranks = ordered["rank"].to_numpy()
            if not np.array_equal(ranks, np.arange(1, len(ordered) + 1)):
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key} has non-contiguous ranks"
                )
            expected = ordered["expected_events"].to_numpy(dtype=float)
            if np.any(np.diff(expected) > CUMULATIVE_ATOL):
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key} is not ordered by expected potential"
                )
            cumulative = ordered["cumulative_potential_pct"].to_numpy(dtype=float)
            total = float(np.nansum(expected))
            if total <= 0:
                if np.isfinite(cumulative).any():
                    raise ValueError(
                        f"{entity_type} ranking scope {scope_key} has zero total potential but a "
                        "cumulative share; there is no concentration to describe"
                    )
                continue
            if abs(cumulative[-1] - 100.0) > CUMULATIVE_ATOL:
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key} ends at "
                    f"{cumulative[-1]:.6f}% instead of 100%"
                )
            if np.any(np.diff(cumulative) < -CUMULATIVE_ATOL):
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key} has a non-monotonic cumulative "
                    "share"
                )
            rebuilt = np.cumsum(expected) / total * 100.0
            if np.any(np.abs(rebuilt - cumulative) > 1e-6):
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key} cumulative share does not match its "
                    "own expected potential"
                )
            flagged = ordered["is_top_80pct_pareto"].astype(bool).to_numpy()
            # The flag is a rule, not a hint, so it is rebuilt from the ranking and compared
            # exactly rather than spot-checked where it happens to be raised: an entity is in the
            # prefix when the cumulative share *before* it is still below the threshold. Checking
            # it this way is what catches a scope where nothing at all is flagged -- in a scope
            # with potential, rank 1 always qualifies, because nothing precedes it -- as well as a
            # prefix that is too long, too short, or not a prefix of the ranking at all.
            rule = (rebuilt - expected / total * 100.0) < PARETO_THRESHOLD_PCT - CUMULATIVE_ATOL
            if not np.array_equal(flagged, rule):
                wrong = (np.flatnonzero(flagged != rule) + 1).tolist()
                raise ValueError(
                    f"{entity_type} ranking scope {scope_key}: is_top_80pct_pareto disagrees with "
                    f"the 80% concentration prefix at rank(s) {wrong[:5]}; the prefix holds "
                    f"{int(rule.sum())} of {len(rule)} entities, the flag holds "
                    f"{int(flagged.sum())}"
                )


def provider_potential_from_cells(plan_rows: pd.DataFrame, network: pd.DataFrame) -> pd.Series:
    """Per service, the provider potential the plan cells and the declared shares imply.

    This is the provider allocation computed without the row expansion `rank_providers` uses: the
    declared shares are collapsed to one sum per plan cell first, so the join is many-to-one and
    each cell contributes `events * declared share sum` exactly once. `rank_providers` instead
    joins many-to-many and sums over the expanded rows, which is the same quantity only as long as
    the expansion is exactly one row per (cell row, declared provider). An expansion that repeats
    a cell -- a key that collides, a share row that survives deduplication twice -- inflates its
    total there and not here, which is what makes this worth checking rather than restating.
    """
    shares = declared_provider_shares(network)
    per_cell = (
        shares.groupby(list(PROVIDER_CELL_KEYS), sort=False)["_share"]
        .sum()
        .rename("_cell_share")
        .reset_index()
    )
    # The same keys `rank_providers` merges on, untouched, so this agrees with it about which
    # cells are declared and disagrees only about the arithmetic.
    cells = plan_rows[["category", *PROVIDER_CELL_KEYS, "predicted_expected_events"]].merge(
        per_cell, how="inner", on=list(PROVIDER_CELL_KEYS), validate="many_to_one"
    )
    events = cells["predicted_expected_events"].to_numpy(dtype=float)
    cell_share = cells["_cell_share"].to_numpy(dtype=float)
    allocated = cells.assign(_allocated=events * cell_share)
    return allocated.groupby("category")["_allocated"].sum()


def assert_potential_is_conserved(frames, base, plan_rows=None, network=None) -> None:
    """Each service's ranked potential equals its source's, so no row was dropped or doubled."""
    municipality = frames.get(ENTITY_MUNICIPALITY)
    if municipality is not None and not municipality.empty:
        source = base.groupby("service")["predicted_expected_events"].sum()
        ranked = municipality.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            got = float(ranked.get(service, 0.0))
            if not np.isclose(got, float(total), rtol=1e-9, atol=1e-6):
                raise ValueError(
                    f"municipality ranking for {service} totals {got:.6f} expected events but the "
                    f"prediction base totals {float(total):.6f}"
                )
    plan = frames.get(ENTITY_PLAN)
    if plan is not None and not plan.empty and plan_rows is not None:
        source = plan_rows.groupby("category")["predicted_expected_events"].sum()
        ranked = plan.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            got = float(ranked.get(service, 0.0))
            if not np.isclose(got, float(total), rtol=1e-9, atol=1e-6):
                raise ValueError(
                    f"plan ranking for {service} totals {got:.6f} expected events but the "
                    f"post-stratified rows total {float(total):.6f}"
                )
    provider = frames.get(ENTITY_PROVIDER)
    have_provider_source = plan_rows is not None and network is not None
    if provider is not None and not provider.empty and have_provider_source:
        source = provider_potential_from_cells(plan_rows, network)
        ranked = provider.groupby("service")["expected_events"].sum()
        for service, total in source.items():
            got = float(ranked.get(service, 0.0))
            if not np.isclose(got, float(total), rtol=1e-9, atol=1e-6):
                raise ValueError(
                    f"provider ranking for {service} totals {got:.6f} allocated events but the "
                    f"plan cells times their declared shares total {float(total):.6f}"
                )


def assert_no_provider_names(text: str, provider_names) -> None:
    """Raise if any provider name appears in `text`; the provider ranking is written only after."""
    for name in provider_names:
        if name is None or pd.isna(name):
            continue
        candidate = str(name).strip()
        if len(candidate) < 4:
            # Too short to be a distinguishing name; a bare token would collide with identifiers.
            continue
        if candidate in text:
            raise ValueError(f"provider name leaked into the provider ranking: {candidate!r}")


# ---------------------------------------------------------------------------------------------
# Loading and writing.
# ---------------------------------------------------------------------------------------------


def _require(path: Path, command: str) -> Path:
    if not Path(path).exists():
        raise RankingInputError(f"input not found: {path}. Run `{command}` first.")
    return Path(path)


def load_prediction_base(repo: Path = REPO_ROOT) -> pd.DataFrame:
    """Read the prediction base, unchanged. This module never writes it back."""
    path = _require(Path(repo) / PREDICTION_BASE_REL, "pixi run build-prediction-base")
    return pd.read_csv(path, dtype={"municipality_code": "string"})


def load_plan_rows(repo: Path = REPO_ROOT) -> pd.DataFrame:
    path = _require(Path(repo) / PLAN_ROWS_REL, "pixi run post-stratify-plan")
    # `missing_key_reasons` is empty on almost every row, so pandas infers it per chunk and warns
    # about mixed types on a file this size; pinning it keeps the parse deterministic.
    return pd.read_csv(
        path,
        dtype={
            "CD_MUNICIPIO": "string",
            "CD_OPERADORA": "string",
            "CD_PLANO": "string",
            "missing_key_reasons": "string",
        },
    )


def load_network(repo: Path = REPO_ROOT) -> pd.DataFrame:
    path = _require(Path(repo) / NETWORK_REL, "pixi run extract-network")
    return pd.read_csv(
        path,
        dtype={"CD_MUNICIPIO": "string", "CD_OPERADORA": "string", "CD_PLANO": "string",
               "CD_CNES": "string"},
    )


def load_gate_verdict(repo: Path = REPO_ROOT) -> str:
    """The #207 combined network verdict, carried onto every provider row. Fails closed.

    The BLOCK verdict is the whole reason the provider layer is local, built from declared cells
    only and labelled a scenario. A missing verdict is therefore not an unknown to write onto the
    rows: defaulting it would drop `network_semantics_gate_block` from every provider row and ship
    a declared-share allocation as though the partner export had never been graded. The layer is
    refused instead. `build` asks for the verdict only when that layer is requested, so a
    municipality-only run still does not need the file.
    """
    path = _require(Path(repo) / NETWORK_GATES_REL, "pixi run network-gates")
    verdict = json.loads(path.read_text(encoding="utf-8")).get("verdict")
    if verdict is None or not str(verdict).strip():
        raise RankingInputError(
            f"{path} carries no verdict, so the provider layer cannot be labelled with the "
            "network gate that justifies it. Run `pixi run network-gates` to regrade the export."
        )
    return str(verdict)


def write_ranking(frame: pd.DataFrame, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame[OUTPUT_COLUMNS].to_csv(path, index=False)
    return path


def write_provider_ranking(rendered: str, path: Path) -> Path:
    """Write the already-guarded provider CSV to the Git-ignored PARTNER_CONFIDENTIAL tree.

    `rendered` is the text `build` ran `assert_no_provider_names` over, so what lands on disk has
    been through the guard rather than past it. The guard cannot run here: by the time this is
    called the municipality and plan files are already written, and a leak caught at that point
    fails the run with two fresh ranking files on disk and the previous summary still in place.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(rendered, encoding="utf-8", newline="")
    return path


def _markdown_cell(value) -> str:
    """A cell safe to drop into a markdown table.

    `quality_flags` joins its flags with `|`, which would otherwise split one cell into several
    columns and silently shift every column after it.
    """
    if value is None:
        return ""
    return str(value).replace("|", "\\|")


def _markdown_table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join([" --- "] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_markdown_cell(value) for value in row) + " |")
    return "\n".join(lines)


def _fallback_caveat_lines(frame) -> list:
    """One line per service whose ranked potential leans on the table-mean fallback.

    `quality_flags` already says this row by row, but in `breast_imaging` the first two
    municipalities carry over half the service's potential on that fallback, and a reader of the
    top-10 table should not have to add the flagged rows up to notice it. A line is emitted only
    once the flagged share clears `CAVEAT_POTENTIAL_SHARE`, so this stays a caveat about where the
    ranking is thin rather than a second copy of the flag column.
    """
    lines = []
    if frame is None or frame.empty:
        return lines
    flags = frame["quality_flags"].fillna("")
    for service in SERVICES:
        block = frame.loc[frame["service"] == service]
        if block.empty:
            continue
        total = float(block["expected_events"].sum())
        if total <= 0:
            continue
        on_fallback = flags.loc[block.index].str.contains(FLAG_FALLBACK_TABLE_MEAN, regex=False)
        flagged = block.loc[on_fallback].sort_values("rank")
        if flagged.empty:
            continue
        share = float(flagged["expected_events"].sum()) / total
        if share < CAVEAT_POTENTIAL_SHARE:
            continue
        named = ", ".join(
            "{} (rank {})".format(
                _markdown_cell(
                    row["entity_label"] if pd.notna(row["entity_label"]) else row["entity_id"]
                ),
                int(row["rank"]),
            )
            for _, row in flagged.head(CAVEAT_NAMED_ENTITIES).iterrows()
        )
        if len(flagged) > CAVEAT_NAMED_ENTITIES:
            named += f" and {len(flagged) - CAVEAT_NAMED_ENTITIES} other(s)"
        thin = (
            flagged["quality_flags"]
            .fillna("")
            .str.contains(FLAG_DISPERSION_INSUFFICIENT, regex=False)
            .any()
        )
        lines.append(
            f"- **{service}: {share:.0%} of the ranked potential rests on the table-mean "
            f"fallback** -- {named}"
            + (", with insufficient dispersion support" if thin else "")
            + "."
        )
    return lines


def render_summary(frames, gate_verdict=None) -> str:
    """The committed summary: per-service counts, concentration, and the top entities by id.

    Counts and identifiers only. No provider row ever reaches this text -- the provider ranking is
    PARTNER_CONFIDENTIAL and only its per-service entity and scope counts are reported.
    """
    parts = [
        f"# Per-service opportunity ranking -- {REFERENCE_MONTH} (issue #236)",
        "",
        "Produced by `src/business/ranking.py` (`pixi run rank-potential`) from the frozen model's",
        "prediction base, the #206 plan x city post-stratification and the #207 partner network.",
        "Nothing is refit here and neither the frozen model nor the prediction base is modified.",
        "",
    ]

    caveats = _fallback_caveat_lines(frames.get(ENTITY_MUNICIPALITY))
    if caveats:
        parts.extend([
            "## Read the ranking with this in mind",
            "",
            "An entity flagged `fallback_table_mean` is scored from the table mean rather than",
            "from its own stratum, so its rank is weaker evidence than the rank of an entity",
            "scored from its own stratum. `quality_flags` says so on every row it applies to, and",
            "these services carry much of their ranked potential on such entities:",
            "",
            *caveats,
            "",
        ])

    parts.extend([
        "## How to read the tables",
        "",
        "- Ranking key: `expected_events`, inside each service. **No composite cross-service score",
        "  is produced**: the five services are not commensurable and exposure is shared across",
        "  them, so they are never pooled into one number.",
        "- Observed values are reported only at the municipality grain, the grain the claims were",
        "  measured at. The plan and provider rankings leave them empty and say why on every row.",
        "- `is_top_80pct_pareto` is the 80/20 concentration prefix, not a dominance frontier.",
        "- `observed_outside_dispersion_range` compares a municipality's July claim count with the",
        "  model's dispersion range for the *rates* of its strata. That range is not a predictive",
        "  interval for counts, so the flag marks a difference from the model's range and not a",
        "  model error; read it as a prompt to look at the row, not as a miss.",
    ])
    if frames.get(ENTITY_PROVIDER) is None:
        parts.append("- Provider ranking: not built in this run.")
    else:
        parts.append(
            "- Provider ranking: local to one municipality, declared shares only, network gate"
            f" **{gate_verdict}**; PARTNER_CONFIDENTIAL, written only to the Git-ignored tree."
        )
    parts.append("")

    for entity_type in ENTITY_TYPES:
        frame = frames.get(entity_type)
        parts.append(f"## {entity_type} ranking")
        parts.append("")
        if frame is None:
            parts.extend(["Not built in this run.", ""])
            continue
        if frame.empty:
            parts.extend(["No rows.", ""])
            continue
        headers = [
            "Service", "Entities", "Expected events", "Top-80% entities",
            "Top-80% share of entities",
        ]
        if entity_type == ENTITY_PROVIDER:
            headers = [
                "Service", "Local scopes", "Entity rows", "Expected events",
                "Top-80% entity rows",
            ]
        rows = []
        for service in SERVICES:
            block = frame.loc[frame["service"] == service]
            if block.empty:
                continue
            pareto = int(block["is_top_80pct_pareto"].astype(bool).sum())
            if entity_type == ENTITY_PROVIDER:
                rows.append([
                    service,
                    f"{block['scope_municipality_code'].nunique():,}",
                    f"{len(block):,}",
                    f"{block['expected_events'].sum():,.2f}",
                    f"{pareto:,}",
                ])
            else:
                rows.append([
                    service,
                    f"{len(block):,}",
                    f"{block['expected_events'].sum():,.2f}",
                    f"{pareto:,}",
                    f"{pareto / len(block):.1%}",
                ])
        parts.extend([_markdown_table(headers, rows), ""])

        if entity_type == ENTITY_PROVIDER:
            parts.extend([
                "Per-provider rows are not listed: the provider layer is PARTNER_CONFIDENTIAL.",
                "",
            ])
            continue

        top_headers = [
            "Rank", "Entity", "Expected events", "Cumulative %", "Top 80%", "Quality flags",
        ]
        if entity_type == ENTITY_MUNICIPALITY:
            top_headers.insert(2, "Observed claims")
        for service in SERVICES:
            block = frame.loc[frame["service"] == service].sort_values("rank").head(SUMMARY_TOP_N)
            if block.empty:
                continue
            parts.extend([f"### {service} -- top {len(block)}", ""])
            rows = []
            for _, row in block.iterrows():
                entry = [
                    int(row["rank"]),
                    f"{row['entity_id']}"
                    + (f" ({row['entity_label']})" if pd.notna(row["entity_label"]) else ""),
                    f"{row['expected_events']:,.2f}",
                    f"{row['cumulative_potential_pct']:.2f}",
                    "yes" if bool(row["is_top_80pct_pareto"]) else "no",
                    row["quality_flags"] or "-",
                ]
                if entity_type == ENTITY_MUNICIPALITY:
                    entry.insert(2, f"{row['observed_claim_count']:,.0f}")
                rows.append(entry)
            parts.extend([_markdown_table(top_headers, rows), ""])

    return "\n".join(parts) + "\n"


class BuildResult(NamedTuple):
    """What a build produces once every gate has passed.

    `provider_csv` is the provider ranking already rendered and already checked for provider
    names, so a caller writes bytes that have been through the guard instead of re-rendering them
    past it. It is None when the provider layer was not built.
    """

    frames: dict
    base: pd.DataFrame
    plan_rows: pd.DataFrame | None
    gate_verdict: str | None
    provider_csv: str | None


def build(
    repo: Path = REPO_ROOT,
    skip_plans: bool = False,
    skip_providers: bool = False,
) -> BuildResult:
    """Build every available ranking and run every gate before returning anything.

    Every gate runs here, the provider name guard included, and the provider CSV is rendered here
    so the guard sees exactly the text that will be written. A caller that writes only what this
    returns therefore cannot leave files behind from a build that was rejected.
    """
    base = load_prediction_base(repo)
    frames = {ENTITY_MUNICIPALITY: rank_municipalities(base)}
    plan_rows = None
    if not skip_plans or not skip_providers:
        try:
            plan_rows = load_plan_rows(repo)
        except RankingInputError:
            if not (skip_plans and skip_providers):
                raise
    if not skip_plans and plan_rows is not None:
        frames[ENTITY_PLAN] = rank_plans(plan_rows, base)

    gate_verdict = None
    network = None
    if not skip_providers and plan_rows is not None:
        # The verdict is loaded before the layer is built, not defaulted onto its rows.
        gate_verdict = load_gate_verdict(repo)
        network = load_network(repo)
        frames[ENTITY_PROVIDER] = rank_providers(
            plan_rows, network, base, gate_verdict, load_share_sum_tolerance(repo)
        )

    assert_no_composite_cross_service_score(frames)
    assert_observed_grain_discipline(frames)
    assert_ranking_integrity(frames)
    assert_potential_is_conserved(frames, base, plan_rows, network)

    provider_csv = None
    if network is not None:
        if PROVIDER_NAME_COLUMN not in network.columns:
            raise KeyError(
                f"the network export carries no {PROVIDER_NAME_COLUMN!r} column, so the provider "
                "name guard has nothing to check against; refusing to build a provider ranking "
                "that cannot be checked"
            )
        provider_csv = frames[ENTITY_PROVIDER][OUTPUT_COLUMNS].to_csv(index=False)
        assert_no_provider_names(provider_csv, pd.unique(network[PROVIDER_NAME_COLUMN].dropna()))
    return BuildResult(frames, base, plan_rows, gate_verdict, provider_csv)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Per-service opportunity ranking (#236).")
    parser.add_argument("--selfcheck", action="store_true", help="run synthetic self-checks only")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--skip-plans", action="store_true", help="skip the plan ranking")
    parser.add_argument("--skip-providers", action="store_true", help="skip the provider ranking")
    parser.add_argument("--municipality-out", type=Path, default=None)
    parser.add_argument("--plan-out", type=Path, default=None)
    parser.add_argument("--provider-out", type=Path, default=None)
    parser.add_argument("--summary-out", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        print("selfcheck: ok")
        return 0

    repo = args.repo.resolve()
    # Nothing below this line is written unless every gate inside `build` passed.
    result = build(repo, args.skip_plans, args.skip_providers)
    frames = result.frames

    municipality_out = args.municipality_out or repo / MUNICIPALITY_OUT_REL
    write_ranking(frames[ENTITY_MUNICIPALITY], municipality_out)
    print(f"[municipality] {len(frames[ENTITY_MUNICIPALITY]):,} rows -> {municipality_out}")

    if ENTITY_PLAN in frames:
        plan_out = args.plan_out or repo / PLAN_OUT_REL
        write_ranking(frames[ENTITY_PLAN], plan_out)
        print(f"[plan] {len(frames[ENTITY_PLAN]):,} rows -> {plan_out}")

    if ENTITY_PROVIDER in frames:
        provider_out = args.provider_out or repo / PROVIDER_OUT_REL
        write_provider_ranking(result.provider_csv, provider_out)
        print(
            f"[provider] {len(frames[ENTITY_PROVIDER]):,} rows across "
            f"{frames[ENTITY_PROVIDER]['scope_municipality_code'].nunique():,} local scopes "
            f"-> {provider_out} (PARTNER_CONFIDENTIAL, not committed)"
        )

    # The committed summary describes all three layers. A partial run would rewrite it with "Not
    # built in this run." sections and leave the working tree dirty, so it is left alone;
    # `--summary-out` still writes a partial summary wherever it is pointed.
    full_build = ENTITY_PLAN in frames and ENTITY_PROVIDER in frames
    if args.summary_out is not None or full_build:
        summary_out = args.summary_out or repo / SUMMARY_OUT_REL
        summary_out.parent.mkdir(parents=True, exist_ok=True)
        summary_out.write_text(render_summary(frames, result.gate_verdict), encoding="utf-8")
        print(f"[summary] -> {summary_out}")
    else:
        print(
            f"[summary] skipped: a partial build does not rewrite {repo / SUMMARY_OUT_REL}; "
            "pass --summary-out <path> to write one elsewhere"
        )
    return 0


# ---------------------------------------------------------------------------------------------
# Synthetic self-checks: never read data/ or outputs/, so CI runs what a developer runs.
# ---------------------------------------------------------------------------------------------


def _synthetic_base() -> pd.DataFrame:
    """A prediction base with a known concentration, one thin stratum and one uncovered range."""
    rows = []
    # Potential per municipality, chosen so breast_imaging concentrates 80% in the first two of
    # four municipalities: 50, 30, 15, 5 -> cumulative 50, 80, 95, 100.
    design = {
        "breast_imaging": [("110001", "AC", 50.0), ("110002", "AC", 30.0),
                           ("120003", "RO", 15.0), ("120004", "RO", 5.0)],
        "radiotherapy": [("110001", "AC", 4.0), ("110002", "AC", 3.0),
                         ("120003", "RO", 2.0), ("120004", "RO", 1.0)],
        # A service with no potential anywhere: the zero-total scope.
        "other_procedural": [("110001", "AC", 0.0), ("110002", "AC", 0.0),
                             ("120003", "RO", 0.0), ("120004", "RO", 0.0)],
    }
    # The dispersion range is a property of the benchmark stratum, not of the municipality, so it
    # is derived from a per-service reference rate and is identical across the stratum's rows --
    # exactly as `uncertainty.py` produces it.
    reference_rate = {"breast_imaging": 30.0, "radiotherapy": 2.5, "other_procedural": 0.0}
    for service, entries in design.items():
        for municipality, state, events in entries:
            exposure = 1000.0
            low_rate = reference_rate[service] * 0.5
            high_rate = reference_rate[service] * 1.5
            rows.append({
                "period": "2025-07",
                "reference_month": REFERENCE_MONTH,
                "municipality_code": municipality,
                "municipality_name": f"CITY {municipality}",
                "state": state,
                "service": service,
                "age_bucket": "40-49",
                "sex": "Feminino",
                "exposure_active_beneficiaries": exposure,
                "observed_claim_count": events + 1.0,
                "observed_rate_per_1000": (events + 1.0) / exposure * RATE_SCALE,
                "predicted_rate_per_1000": events / exposure * RATE_SCALE,
                "predicted_expected_events": events,
                "dispersion_low_rate_per_1000": low_rate,
                "dispersion_high_rate_per_1000": high_rate,
                "dispersion_status": "stratum",
                "dispersion_covers_observed": True,
                "utilization_benchmark_gap": 1.0 / exposure * RATE_SCALE,
                "utilization_benchmark_gap_events": 1.0,
                "prediction_origin": (
                    "OOF_DEVELOPMENT" if municipality.startswith("11") else "SEALED_HOLDOUT"
                ),
                "split": "development" if municipality.startswith("11") else "sealed_holdout",
                "oof_fold": 0 if municipality.startswith("11") else -1,
                "training_support_n": 12,
                "training_support_exposure": 5000.0,
                "fallback_level": scoring.FALLBACK_STRATUM,
                "out_of_support_flag": False,
                "segment_label": "S1",
                "observed_evidence_type": "OBSERVED",
                "predicted_evidence_type": "MODEL_PREDICTED",
                "model_id": "stratified_rate_benchmark",
                "model_version": "art7-frozen",
            })
    frame = pd.DataFrame(rows)
    # The sealed rows must cover every stratum the plan layer will ask about, so add the sealed
    # twin of each (state, service) stratum that only development rows carry.
    sealed_states = set(zip(frame.loc[frame["split"] == "sealed_holdout", "state"],
                            frame.loc[frame["split"] == "sealed_holdout", "service"]))
    extra = []
    for (state, service), group in frame.groupby(["state", "service"], sort=False):
        if (state, service) in sealed_states:
            continue
        twin = group.iloc[0].to_dict()
        twin.update({
            "municipality_code": f"{state}-sealed",
            "municipality_name": f"SEALED {state}",
            "split": "sealed_holdout",
            "prediction_origin": "SEALED_HOLDOUT",
            "oof_fold": -1,
            "predicted_expected_events": 0.0,
            "observed_claim_count": 0.0,
            "exposure_active_beneficiaries": 1.0,
        })
        extra.append(twin)
    if extra:
        frame = pd.concat([frame, pd.DataFrame(extra)], ignore_index=True)
    # One row out of support, so the flags have something to raise.
    flagged = (frame["service"] == "radiotherapy") & (frame["municipality_code"] == "120004")
    frame.loc[flagged, "fallback_level"] = scoring.FALLBACK_TABLE_MEAN
    frame.loc[flagged, "out_of_support_flag"] = True
    frame.loc[flagged, "dispersion_covers_observed"] = False
    return frame


def _synthetic_plan_rows() -> pd.DataFrame:
    """Plan x city rows in the #206 output shape, two plans per municipality."""
    rows = []
    for service in ("breast_imaging", "radiotherapy", "other_procedural"):
        for municipality, state in (("110001", "AC"), ("120003", "RO"), ("120005", "RO")):
            for operator, plan, events in (("0001", "111", 6.0), ("0002", "222", 2.0),
                                           ("0003", "333", 10.0)):
                rows.append({
                    "reference_month": REFERENCE_MONTH,
                    "CD_MUNICIPIO": municipality,
                    "SG_UF": state,
                    "CD_OPERADORA": operator,
                    "CD_PLANO": plan,
                    "category": service,
                    "age_bucket": "40-49",
                    "SEXO": "Feminino",
                    "QT_BENEFICIARIO_ATIVO": 500.0,
                    "predicted_rate_per_1000": events / 500.0 * RATE_SCALE,
                    "predicted_expected_events": events if service != "other_procedural" else 0.0,
                    "training_support_n": 12,
                    "training_support_exposure": 5000.0,
                    "fallback_level": scoring.FALLBACK_STRATUM,
                    "out_of_support_flag": False,
                    "evidence_type": "POST_STRATIFIED",
                    "prediction_origin": "OPERATIONAL",
                    "model_version": "art7-frozen",
                    "plan_behavior_modeled": False,
                    "post_stratification_assumption": "shared_rate_within_profile",
                    "missing_key_reasons": "",
                })
    return pd.DataFrame(rows)


def _synthetic_network() -> pd.DataFrame:
    """A network where one cell declares a full share, one declares part, and one declares none."""
    return pd.DataFrame([
        # 110001 / plan 0001-111: two providers, 70% + 30% = the whole cell
        {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
         "CD_CNES": "2001", "NM_ESTABELECIMENTO_SAUDE": "HOSPITAL ALPHA",
         "CD_MUNICIPIO": "110001", "MARKET_SHARE_PCT_RAW": 70.0, "MARKET_SHARE_PCT_INT": 700},
        # the export repeats a provider row; the repeat must not double its share
        {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
         "CD_CNES": "2001", "NM_ESTABELECIMENTO_SAUDE": "HOSPITAL ALPHA",
         "CD_MUNICIPIO": "110001", "MARKET_SHARE_PCT_RAW": 70.0, "MARKET_SHARE_PCT_INT": 700},
        {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
         "CD_CNES": "2002", "NM_ESTABELECIMENTO_SAUDE": "CLINICA BETA",
         "CD_MUNICIPIO": "110001", "MARKET_SHARE_PCT_RAW": 30.0, "MARKET_SHARE_PCT_INT": 300},
        # 120003 / plan 0001-111: one provider declaring 40%, so the universe is incomplete
        {"SG_UF": "RO", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
         "CD_CNES": "2003", "NM_ESTABELECIMENTO_SAUDE": "HOSPITAL GAMMA",
         "CD_MUNICIPIO": "120003", "MARKET_SHARE_PCT_RAW": 40.0, "MARKET_SHARE_PCT_INT": 400},
        # plan 0002-222 declares nothing anywhere: dropped, never ranked
        {"SG_UF": "AC", "CD_OPERADORA": "0002", "ID_PLANO": "20", "CD_PLANO": "222",
         "CD_CNES": "2004", "NM_ESTABELECIMENTO_SAUDE": "HOSPITAL DELTA",
         "CD_MUNICIPIO": "110001", "MARKET_SHARE_PCT_RAW": 0.0, "MARKET_SHARE_PCT_INT": 0},
        # 120005 / plan 0003-333: 60% + 39.5% = 0.995, complete within the gate's own tolerance.
        # `CD_CNES` arrives float-formatted, as the #207 extraction writes it.
        {"SG_UF": "RO", "CD_OPERADORA": "0003", "ID_PLANO": "30", "CD_PLANO": "333",
         "CD_CNES": "2005.0", "NM_ESTABELECIMENTO_SAUDE": "HOSPITAL EPSILON",
         "CD_MUNICIPIO": "120005", "MARKET_SHARE_PCT_RAW": 60.0, "MARKET_SHARE_PCT_INT": 600},
        {"SG_UF": "RO", "CD_OPERADORA": "0003", "ID_PLANO": "30", "CD_PLANO": "333",
         "CD_CNES": "2006.0", "NM_ESTABELECIMENTO_SAUDE": "CLINICA ZETA",
         "CD_MUNICIPIO": "120005", "MARKET_SHARE_PCT_RAW": 39.5, "MARKET_SHARE_PCT_INT": 395},
    ])


def _selfcheck() -> None:
    """Synthetic-only checks: never reads `data/` or `outputs/`, safe to run in CI."""
    base = _synthetic_base()
    plan_rows = _synthetic_plan_rows()
    network = _synthetic_network()

    municipality = rank_municipalities(base)
    assert list(municipality.columns) == OUTPUT_COLUMNS, "municipality ranking is off schema"

    # The designed concentration: 50/30/15/5 -> cumulative 50, 80, 95, 100 and a two-entity
    # Pareto prefix, because rank 2 is the entity that carries the ranking to exactly 80%.
    imaging = municipality.loc[
        (municipality["service"] == "breast_imaging") & (municipality["entity_id"] != "AC-sealed")
    ].sort_values("rank")
    imaging = imaging.loc[~imaging["entity_id"].str.endswith("-sealed")]
    assert imaging["entity_id"].tolist()[:4] == ["110001", "110002", "120003", "120004"], \
        imaging["entity_id"].tolist()
    cumulative = imaging["cumulative_potential_pct"].to_numpy(dtype=float)
    assert np.allclose(cumulative[:4], [50.0, 80.0, 95.0, 100.0]), cumulative[:4]
    assert imaging["is_top_80pct_pareto"].tolist()[:4] == [True, True, False, False], \
        imaging["is_top_80pct_pareto"].tolist()[:4]
    # Exactly 100% at the last entity, pinned.
    assert float(imaging["cumulative_potential_pct"].iloc[-1]) == 100.0

    # Observed values are present at the municipality grain, with a gap that follows them.
    assert municipality["observed_grain_match"].all()
    assert municipality["observed_claim_count"].notna().all()
    assert municipality["observed_evidence_type"].eq(OBSERVED_AGGREGATE_EVIDENCE).all()
    first = imaging.iloc[0]
    assert np.isclose(first["observed_claim_count"], 51.0)
    assert np.isclose(first["utilization_benchmark_gap_events"], 1.0)
    assert np.isclose(
        first["utilization_benchmark_gap_rate_per_1000"],
        first["observed_rate_per_1000"] - first["expected_rate_per_1000"],
    )
    # The dispersion range is the comonotone sum of the rows' ranges: the stratum's 15-45 per
    # 1,000 over 1,000 beneficiaries. The top municipality's 51 observed claims fall above it,
    # which is what `observed_outside_dispersion_range` exists to say.
    assert np.isclose(first["dispersion_low_events"], 15.0)
    assert np.isclose(first["dispersion_high_events"], 45.0)
    assert first["dispersion_label"] == DISPERSION_LABEL
    assert FLAG_OBSERVED_OUTSIDE_RANGE in first["quality_flags"]

    # A zero-potential service has no concentration to describe.
    zero = municipality.loc[municipality["service"] == "other_procedural"]
    assert zero["cumulative_potential_pct"].isna().all()
    assert not zero["is_top_80pct_pareto"].any()
    assert zero["quality_flags"].str.contains(FLAG_ZERO_POTENTIAL).all()

    # The out-of-support row raises its flags on the entity that carries it.
    flagged = municipality.loc[
        (municipality["service"] == "radiotherapy") & (municipality["entity_id"] == "120004")
    ].iloc[0]
    assert FLAG_OUT_OF_SUPPORT in flagged["quality_flags"]
    assert FLAG_FALLBACK_TABLE_MEAN in flagged["quality_flags"]
    assert np.isclose(float(flagged["dispersion_covers_observed_rows_share"]), 0.0)

    plan = rank_plans(plan_rows, base)
    assert list(plan.columns) == OUTPUT_COLUMNS, "plan ranking is off schema"
    assert not plan["observed_grain_match"].any()
    for column in OBSERVED_COLUMNS:
        assert plan[column].isna().all(), f"plan ranking leaked {column}"
    assert plan["observed_omitted_reason"].notna().all()
    assert plan["expected_evidence_type"].eq("POST_STRATIFIED").all()
    # A plan spanning two states reports MULTI rather than picking one.
    spanning = plan.loc[
        (plan["service"] == "breast_imaging") & (plan["entity_id"] == "0001/111")
    ].iloc[0]
    assert spanning["state"] == "MULTI", spanning["state"]
    # 6.0 expected events in each of the three municipalities the plan covers.
    assert np.isclose(float(spanning["expected_events"]), 18.0), spanning["expected_events"]
    # The plan layer inherits the canonical stratum range, so it is not empty.
    assert plan.loc[plan["expected_events"] > 0, "dispersion_low_events"].notna().all()

    providers = rank_providers(plan_rows, network, base, gate_verdict="BLOCK")
    assert list(providers.columns) == OUTPUT_COLUMNS, "provider ranking is off schema"
    assert not providers["observed_grain_match"].any()
    for column in OBSERVED_COLUMNS:
        assert providers[column].isna().all(), f"provider ranking leaked {column}"
    assert providers["expected_evidence_type"].eq("SCENARIO_ALLOCATED").all()
    assert providers["ranking_scope"].eq(SCOPE_SERVICE_MUNICIPALITY).all()
    assert providers["entity_label"].isna().all(), "a provider row carries a label"
    # The undeclared plan is absent; a float-formatted CD_CNES is an identifier again, not "2005.0".
    assert set(providers["entity_id"]) == {"2001", "2002", "2003", "2005", "2006"}, \
        set(providers["entity_id"])
    local = providers.loc[
        (providers["service"] == "breast_imaging")
        & (providers["scope_municipality_code"] == "110001")
    ].sort_values("rank")
    assert local["entity_id"].tolist() == ["2001", "2002"]
    # 70% and 30% of the cell's 6.0 expected events, and the local scope ends at 100%.
    assert np.allclose(local["expected_events"].to_numpy(dtype=float), [4.2, 1.8])
    assert np.allclose(local["cumulative_potential_pct"].to_numpy(dtype=float), [70.0, 100.0])
    assert local["is_top_80pct_pareto"].tolist() == [True, True]
    # The partly declared cell raises the incomplete-share flag; the full one does not, and nor
    # does the one that sums to 0.995, which the #207 gate also counts as fully declared.
    partial = providers.loc[providers["entity_id"] == "2003"].iloc[0]
    assert FLAG_INCOMPLETE_DECLARED_SHARE in partial["quality_flags"]
    assert FLAG_NETWORK_GATE_BLOCK in partial["quality_flags"]
    assert FLAG_INCOMPLETE_DECLARED_SHARE not in local.iloc[0]["quality_flags"]
    near_full = providers.loc[providers["entity_id"] == "2005"].iloc[0]
    assert FLAG_INCOMPLETE_DECLARED_SHARE not in near_full["quality_flags"], \
        near_full["quality_flags"]

    frames = {ENTITY_MUNICIPALITY: municipality, ENTITY_PLAN: plan, ENTITY_PROVIDER: providers}
    assert_no_composite_cross_service_score(frames)
    assert_observed_grain_discipline(frames)
    assert_ranking_integrity(frames)
    assert_potential_is_conserved(frames, base, plan_rows, network)

    # The gates must actually fire. A pooled "all services" row:
    pooled = municipality.copy()
    pooled.loc[pooled.index[0], "service"] = "all_services"
    try:
        assert_no_composite_cross_service_score({ENTITY_MUNICIPALITY: pooled})
    except ValueError:
        pass
    else:
        raise AssertionError("a pooled service bucket was not refused")

    # A column that reads as a cross-service score:
    scored = municipality.copy()
    scored["composite_potential_score"] = 1.0
    try:
        assert_no_composite_cross_service_score({ENTITY_MUNICIPALITY: scored})
    except ValueError:
        pass
    else:
        raise AssertionError("a composite score column was not refused")

    # An observed value leaking into the plan ranking:
    leaked = plan.copy()
    leaked.loc[leaked.index[0], "observed_claim_count"] = 7.0
    try:
        assert_observed_grain_discipline({ENTITY_PLAN: leaked})
    except ValueError:
        pass
    else:
        raise AssertionError("an off-grain observed value was not refused")

    # A cumulative share that does not reach 100%:
    truncated = municipality.loc[municipality["service"] == "breast_imaging"].iloc[:2].copy()
    try:
        assert_ranking_integrity({ENTITY_MUNICIPALITY: truncated})
    except ValueError:
        pass
    else:
        raise AssertionError("a ranking that stops short of 100% was not refused")

    # A scope in which nothing is flagged at all. The flag is a rule, so a scope that carries
    # potential always has at least its first entity in the prefix.
    unflagged = municipality.copy()
    unflagged.loc[unflagged["service"] == "breast_imaging", "is_top_80pct_pareto"] = False
    try:
        assert_ranking_integrity({ENTITY_MUNICIPALITY: unflagged})
    except ValueError:
        pass
    else:
        raise AssertionError("a scope with an empty Pareto prefix was not refused")

    # A Pareto prefix one entity longer than the shortest one reaching 80%:
    overlong = municipality.copy()
    third = (overlong["service"] == "breast_imaging") & (overlong["rank"] == 3)
    overlong.loc[third, "is_top_80pct_pareto"] = True
    try:
        assert_ranking_integrity({ENTITY_MUNICIPALITY: overlong})
    except ValueError:
        pass
    else:
        raise AssertionError("a Pareto prefix longer than the shortest one was not refused")

    # A damaged source row, which a groupby sum would absorb instead of reporting. The entity
    # total stays finite, so only the source-grain check catches it.
    damaged_values = (np.nan, -5.0)
    for value in damaged_values:
        column = "predicted_expected_events"
        damaged = base.copy()
        damaged.loc[damaged.index[0], column] = value
        try:
            rank_municipalities(damaged)
        except ValueError:
            pass
        else:
            raise AssertionError(f"a {value} {column} in the prediction base was not refused")

    # The provider layer must be conserved against the plan cells and the declared shares.
    double_counted = providers.copy()
    double_counted.loc[double_counted.index[0], "expected_events"] *= 2.0
    try:
        assert_potential_is_conserved(
            {ENTITY_PROVIDER: double_counted}, base, plan_rows, network
        )
    except ValueError:
        pass
    else:
        raise AssertionError("a double-counted provider allocation was not refused")

    # A provider name reaching the rendered output:
    try:
        assert_no_provider_names("rank,entity_id\n1,HOSPITAL ALPHA\n", ["HOSPITAL ALPHA"])
    except ValueError:
        pass
    else:
        raise AssertionError("a leaked provider name was not refused")

    # The summary renders and carries no provider identifier or name.
    summary = render_summary(frames, "BLOCK")
    assert "No composite cross-service score" in summary
    for name in ("HOSPITAL ALPHA", "CLINICA BETA", "HOSPITAL GAMMA"):
        assert name not in summary, f"{name} reached the committed summary"
    for provider_id in ("2001", "2002", "2003"):
        assert f"| {provider_id} " not in summary, \
            f"provider {provider_id} was listed in the summary"


if __name__ == "__main__":
    raise SystemExit(main())
