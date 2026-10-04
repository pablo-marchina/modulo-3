from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import domain

RATE_SCALE = 1000.0
RATE_TOLERANCE = 1e-6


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


class DatasetRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cd_municipio: str = Field(min_length=1, max_length=16)
    sg_uf: str = Field(pattern=r"^[A-Z]{2}$")
    nm_municipio: str | None = Field(default=None, max_length=128)
    category: str
    age_bucket: str
    sexo: str
    exposure: int = Field(default=0, ge=0)
    claim_count: int = Field(default=0, ge=0)
    observed_rate_per_1000: float | None = Field(default=None, ge=0)
    predicted_rate_per_1000: float | None = Field(default=None, ge=0)
    predicted_expected_events: float | None = Field(default=None, ge=0)
    observed_evidence_type: str = "OBSERVED"
    predicted_evidence_type: str | None = "MODEL_PREDICTED"
    prediction_origin: str | None = "OPERATIONAL"
    model_id: str | None = Field(default=None, max_length=64)
    model_version: str | None = Field(default=None, max_length=32)

    @field_validator("sg_uf")
    @classmethod
    def _known_uf(cls, value: str) -> str:
        if value not in domain.NORTH_STATES:
            raise ValueError(f"unknown North state {value!r}")
        return value

    @field_validator("category")
    @classmethod
    def _known_category(cls, value: str) -> str:
        if value not in domain.SERVICES:
            raise ValueError(f"unknown category {value!r}")
        return value

    @field_validator("age_bucket")
    @classmethod
    def _known_age_bucket(cls, value: str) -> str:
        if value not in domain.AGE_BUCKET_ORDER:
            raise ValueError(f"unknown age_bucket {value!r}")
        return value

    @field_validator("sexo")
    @classmethod
    def _known_sex(cls, value: str) -> str:
        if value not in domain.SEXES:
            raise ValueError(f"unknown sexo {value!r}")
        return value

    @field_validator("observed_evidence_type")
    @classmethod
    def _known_observed_evidence(cls, value: str) -> str:
        if value not in domain.EVIDENCE_TYPES:
            raise ValueError(f"unknown observed_evidence_type {value!r}")
        return value

    @field_validator("predicted_evidence_type")
    @classmethod
    def _known_predicted_evidence(cls, value: str | None) -> str | None:
        if value is not None and value not in domain.EVIDENCE_TYPES:
            raise ValueError(f"unknown predicted_evidence_type {value!r}")
        return value

    @field_validator("prediction_origin")
    @classmethod
    def _known_origin(cls, value: str | None) -> str | None:
        if value is not None and value not in domain.PREDICTION_ORIGINS:
            raise ValueError(f"unknown prediction_origin {value!r}")
        return value

    @model_validator(mode="after")
    def _rates_match_counts(self) -> "DatasetRow":
        if self.observed_rate_per_1000 is not None and self.exposure:
            expected = self.claim_count / self.exposure * RATE_SCALE
            if abs(expected - self.observed_rate_per_1000) > max(RATE_TOLERANCE, expected * 1e-6):
                raise ValueError(
                    "observed_rate_per_1000 does not match claim_count / exposure * 1000"
                )
        if (
            self.predicted_expected_events is not None
            and self.predicted_rate_per_1000 is not None
        ):
            expected_events = self.predicted_rate_per_1000 / RATE_SCALE * self.exposure
            if abs(expected_events - self.predicted_expected_events) > max(
                RATE_TOLERANCE, abs(expected_events) * 1e-6
            ):
                raise ValueError(
                    "predicted_expected_events does not match "
                    "predicted_rate_per_1000 / 1000 * exposure"
                )
        return self


class DatasetCreate(BaseModel):
    period_code: str = Field(pattern=r"^\d{6}$")
    label: str = Field(min_length=1, max_length=64)
    reference_month: date
    source: Literal["ans", "synthetic"] = "ans"
    rows: list[dict[str, Any]] = Field(min_length=1)

    @model_validator(mode="after")
    def _period_matches_reference_month(self) -> "DatasetCreate":
        expected = f"{self.reference_month:%Y%m}"
        if self.period_code != expected:
            raise ValueError(
                f"period_code {self.period_code} does not match reference_month {expected}"
            )
        return self


class DatasetCreated(BaseModel):
    period_code: str
    rows_ingested: int
