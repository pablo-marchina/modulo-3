from datetime import date

from pydantic import BaseModel


class GateOut(BaseModel):
    open: bool
    reason: str
    provisional: bool = True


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


class PlanCityOut(BaseModel):
    period_code: str
    cd_municipio: str
    sg_uf: str
    nm_municipio: str | None
    tier: str
    score: float
    rank: int
    recommended_service: str | None
    rationale: str | None
    model_id: str | None


class DatasetCreated(BaseModel):
    period_code: str
    rows_ingested: int
