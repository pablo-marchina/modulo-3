from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

PERIOD_CODE_LENGTH = 6
UF_LENGTH = 2

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class Period(Base):
    __tablename__ = "periods"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_code: Mapped[str] = mapped_column(String(PERIOD_CODE_LENGTH), unique=True, index=True)
    label: Mapped[str] = mapped_column(String(64))
    reference_month: Mapped[date] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(16), default="ans")
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ModelCard(Base):
    __tablename__ = "model_card"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128))
    family: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(16))
    params: Mapped[dict] = mapped_column(JSON_TYPE, default=dict)
    selection_metric: Mapped[str] = mapped_column(String(64), default="exposure_weighted_mae")
    cv_train_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_test_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_mae_std: Mapped[float | None] = mapped_column(Float, nullable=True)
    train_validation_gap: Mapped[float | None] = mapped_column(Float, nullable=True)
    delta_vs_benchmark: Mapped[float | None] = mapped_column(Float, nullable=True)
    selected: Mapped[bool] = mapped_column(Boolean, default=False)
    recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    sealed_exposure_weighted_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    sealed_event_count_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    sealed_poisson_deviance: Mapped[float | None] = mapped_column(Float, nullable=True)
    sealed_mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    sealed_rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    sealed_r2: Mapped[float | None] = mapped_column(Float, nullable=True)
    config_version: Mapped[str] = mapped_column(String(32), default="202507")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Potential(Base):
    __tablename__ = "potential"
    __table_args__ = (
        UniqueConstraint(
            "period_id",
            "cd_municipio",
            "category",
            "age_bucket",
            "sexo",
            name="uq_potential_grain",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("periods.id"), index=True)
    cd_municipio: Mapped[str] = mapped_column(String(16), index=True)
    sg_uf: Mapped[str] = mapped_column(String(UF_LENGTH), index=True)
    nm_municipio: Mapped[str | None] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    age_bucket: Mapped[str] = mapped_column(String(16), index=True)
    sexo: Mapped[str] = mapped_column(String(16), index=True)
    exposure: Mapped[int] = mapped_column(Integer, default=0)
    claim_count: Mapped[int] = mapped_column(Integer, default=0)
    observed_rate_per_1000: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_rate_per_1000: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_expected_events: Mapped[float | None] = mapped_column(Float, nullable=True)
    observed_evidence_type: Mapped[str] = mapped_column(
        String(24), default="OBSERVED", index=True
    )
    predicted_evidence_type: Mapped[str | None] = mapped_column(
        String(24), nullable=True, index=True
    )
    prediction_origin: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    model_id: Mapped[str | None] = mapped_column(
        ForeignKey("model_card.model_id"), nullable=True
    )
    model_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    training_support_n: Mapped[int | None] = mapped_column(Integer, nullable=True)
    training_support_exposure: Mapped[float | None] = mapped_column(Float, nullable=True)
    fallback_level: Mapped[str | None] = mapped_column(String(24), nullable=True)
    out_of_support_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    dispersion_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    dispersion_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    split: Mapped[str] = mapped_column(String(16), default="development", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Segment(Base):
    __tablename__ = "segments"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("periods.id"), index=True)
    cd_municipio: Mapped[str] = mapped_column(String(16), index=True)
    sg_uf: Mapped[str] = mapped_column(String(UF_LENGTH), index=True)
    cluster_id: Mapped[int] = mapped_column(Integer)
    cluster_label: Mapped[str] = mapped_column(String(64))
    feature_vector: Mapped[dict] = mapped_column(JSON_TYPE, default=dict)
    exposure: Mapped[int] = mapped_column(Integer, default=0)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PlanCity(Base):
    __tablename__ = "plan_city"

    id: Mapped[int] = mapped_column(primary_key=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("periods.id"), index=True)
    cd_municipio: Mapped[str] = mapped_column(String(16), index=True)
    sg_uf: Mapped[str] = mapped_column(String(UF_LENGTH), index=True)
    nm_municipio: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tier: Mapped[str] = mapped_column(String(16))
    score: Mapped[float] = mapped_column(Float, default=0.0)
    rank: Mapped[int] = mapped_column(Integer, default=0)
    recommended_service: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rationale: Mapped[str | None] = mapped_column(String(256), nullable=True)
    model_id: Mapped[str | None] = mapped_column(
        ForeignKey("model_card.model_id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
