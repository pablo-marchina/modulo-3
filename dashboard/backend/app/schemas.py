from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GateOut(BaseModel):
    open: bool
    reason: str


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
    evidence_type: str
    model_id: str | None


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


class DatasetRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cd_municipio: str = Field(min_length=1, max_length=16)
    sg_uf: str = Field(pattern=r"^[A-Z]{2}$")
    nm_municipio: str | None = Field(default=None, max_length=128)
    category: str = Field(min_length=1, max_length=64)
    age_bucket: str = Field(min_length=1, max_length=16)
    sexo: str = Field(min_length=1, max_length=16)
    exposure: int = Field(default=0, ge=0)
    claim_count: int = Field(default=0, ge=0)
    observed_rate_per_1000: float | None = None
    predicted_rate_per_1000: float | None = None
    evidence_type: Literal["observed", "predicted", "proxy"] = "observed"
    model_id: str | None = Field(default=None, max_length=64)


class DatasetCreate(BaseModel):
    period_code: str = Field(pattern=r"^\d{6}$")
    label: str = Field(min_length=1, max_length=64)
    reference_month: date
    source: Literal["ans", "synthetic"] = "ans"
    rows: list[dict[str, Any]] = Field(default_factory=list)


class DatasetCreated(BaseModel):
    period_code: str
    rows_ingested: int
