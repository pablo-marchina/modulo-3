from datetime import date

from pydantic import BaseModel, Field


class GateOut(BaseModel):
    """The release gate as the #185 contract exposes it, kept for compatibility."""

    open: bool
    reason: str
    provisional: bool = True


class LayerGateOut(BaseModel):
    """Whether a data layer can be shown, and why not when it cannot."""

    status: str
    available: bool
    reason: str


class LayerGatesOut(BaseModel):
    plans: LayerGateOut


class PlanFiltersOut(BaseModel):
    """The operator and plan identifiers a period can be filtered by.

    Split out of ``GET /meta``, which every view calls: the plan grain holds thousands of codes,
    so carrying them there made the metadata payload heavy for callers that never filter plans.
    """

    operators: list[str]
    plans: list[str]


class PlanCityOut(BaseModel):
    """One plan's share of a municipality profile, post-stratified from the census.

    ``exposure`` and ``predicted_expected_events`` are the modelled values multiplied by the
    plan's census share, so both are estimates and are labelled ``POST_STRATIFIED``. The rate
    is not in this shape: plan behaviour is not modeled, so every plan carries the same rate
    for a given profile and only the counts are split.
    """

    period_code: str
    cd_municipio: str
    sg_uf: str
    nm_municipio: str | None
    cd_operadora: str
    cd_plano: str
    modalidade: str | None
    category: str
    sexo: str
    age_bucket: str
    exposure: float
    predicted_expected_events: float
    predicted_evidence_type: str
    model_version: str | None = None
    support_n: int
    support_level: str


class CoverageOut(BaseModel):
    """What the census coverage rule did to a slice.

    Reported rather than merely applied, so a partial month is visible as a shorter response
    instead of a silently thinner one. ``dropped_rows`` counts modelled cells removed by the
    rule: an uncovered stratum has no plans in the mix, so no post-stratified row could have
    been built from it.
    """

    rule: str
    modelled_strata: int
    uncovered_strata: int
    dropped_rows: int


class PlansTotalsOut(BaseModel):
    """The basket totals behind a slice.

    ``exposure`` is counted once per (municipality, sex, age bucket): the V2 table repeats a
    cell's exposure across its services, so summing the plan rows would inflate it by the number
    of counted services. ``predicted_expected_events`` is summed over the counted services and
    the selected plans. With every service and no operator/plan filter, ``exposure`` equals any
    single service's exposure and does not grow with the basket.
    """

    exposure: float
    predicted_expected_events: float


class PlansOut(BaseModel):
    """The plans layer envelope.

    ``BLOCK`` is reported as ``available: false`` with no ``rows`` rather than as a refusal
    status code, so a client can render the layer's state and the reason in one response.

    ``counted_services`` names the basket the figures cover: all five when no ``service`` was
    requested, otherwise exactly the subset. Without it a client cannot label a total, and the
    figure is ambiguous between "one service" and "all of them".

    ``operator_scope`` and ``plan_scope`` are ``AGGREGATE`` when the filter was absent and
    ``SELECTED`` when values were given, so a client can tell a basket-wide figure from a
    single operator's without inferring it from the row count.

    ``totals`` is the basket figure the card asks for, so a client does not have to page the
    600k rows to add them up or deduplicate the exposure it repeats.
    """

    available: bool
    gate: LayerGateOut
    counted_services: list[str]
    operator_scope: str
    plan_scope: str
    coverage: CoverageOut
    totals: PlansTotalsOut
    total: int
    limit: int
    offset: int
    rows: list[PlanCityOut] = Field(default_factory=list)


class PeriodOut(BaseModel):
    period_code: str
    label: str
    reference_month: date
    source: str
    is_current: bool


class ModelCardOut(BaseModel):
    model_id: str
    display_name: str
    family: str
    role: str
    params: dict
    selection_metric: str
    cv_train_mae: float | None
    cv_test_mae: float | None
    cv_mae_std: float | None
    train_validation_gap: float | None
    delta_vs_benchmark: float | None
    selected: bool
    recommended: bool
    sealed_exposure_weighted_mae: float | None
    sealed_event_count_mae: float | None
    sealed_poisson_deviance: float | None
    sealed_mae: float | None
    sealed_rmse: float | None
    sealed_r2: float | None
    config_version: str


class MetaOut(BaseModel):
    periods: list[PeriodOut]
    services: list[str]
    ufs: list[str]
    age_buckets: list[str]
    sexes: list[str]
    evidence_types: list[str]
    prediction_origins: list[str]
    models: list[str]
    gate: GateOut
    gates: LayerGatesOut


class PotentialOut(BaseModel):
    period_code: str
    cd_municipio: str
    sg_uf: str
    nm_municipio: str | None
    category: str
    age_bucket: str
    sexo: str
    exposure: int
    claim_count: int
    observed_rate_per_1000: float | None
    predicted_rate_per_1000: float | None
    predicted_expected_events: float | None
    observed_evidence_type: str
    predicted_evidence_type: str | None
    prediction_origin: str | None
    model_id: str | None
    model_version: str | None
    training_support_n: int | None
    training_support_exposure: float | None
    fallback_level: str | None
    out_of_support_flag: bool | None
    dispersion_low: float | None
    dispersion_high: float | None


class RankingRowOut(BaseModel):
    level: str
    sg_uf: str | None
    cd_municipio: str | None
    nm_municipio: str | None
    service: str | None
    measure: str
    exposure: int
    observed_rate_per_1000: float | None
    predicted_rate_per_1000: float | None
    expected_events: float
    rank: int
    pareto: bool


class SegmentOut(BaseModel):
    period_code: str
    cd_municipio: str
    sg_uf: str
    cluster_id: int
    cluster_label: str
    feature_vector: dict
    exposure: int


class DatasetCreated(BaseModel):
    period_code: str
    rows_ingested: int


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    """The signed-in account, as the frontend needs it. Never carries the password hash."""

    email: str
    name: str
    role: str
