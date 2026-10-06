from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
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


class PlanMix(Base):
    """Public beneficiary census split across operators and plans, per profile stratum.

    One row per (municipality, sex, age bucket, operator, plan). The mix is service
    independent, which is what lets ``GET /plans`` join it to :class:`Potential` on the
    profile alone and expand a period's 19,880 modelled cells into its plan grain.
    ``share`` is the plan's share of its stratum's census members and is materialised by the
    loader so the request path needs no window scan.
    """

    __tablename__ = "plan_mix"
    __table_args__ = (
        UniqueConstraint(
            "period_id",
            "cd_municipio",
            "sexo",
            "age_bucket",
            "cd_operadora",
            "cd_plano",
            name="uq_plan_mix_grain",
        ),
        Index("ix_plan_mix_period_operator", "period_id", "cd_operadora"),
        Index("ix_plan_mix_period_plan", "period_id", "cd_plano"),
        Index(
            "ix_plan_mix_period_stratum",
            "period_id",
            "cd_municipio",
            "sexo",
            "age_bucket",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    period_id: Mapped[int] = mapped_column(ForeignKey("periods.id"), index=True)
    cd_municipio: Mapped[str] = mapped_column(String(16), index=True)
    sg_uf: Mapped[str] = mapped_column(String(UF_LENGTH), index=True)
    sexo: Mapped[str] = mapped_column(String(16), index=True)
    age_bucket: Mapped[str] = mapped_column(String(16), index=True)
    cd_operadora: Mapped[str] = mapped_column(String(32), index=True)
    cd_plano: Mapped[str] = mapped_column(String(32), index=True)
    modalidade: Mapped[str | None] = mapped_column(String(64), nullable=True)
    beneficiarios: Mapped[int] = mapped_column(Integer, default=0)
    share: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    """A dashboard account.

    Authentication is per user (app/auth.py): the password is stored as a salted scrypt hash and
    the session is a signed cookie, so this table is all the server keeps. ``role`` is ``admin``
    (may upload months) or ``viewer`` (read-only); accounts are created out of band with
    ``dashboard-create-user`` or the bootstrap admin, never by a public signup.
    """

    __tablename__ = "users"

    ROLE_ADMIN = "admin"
    ROLE_VIEWER = "viewer"
    ROLES = (ROLE_ADMIN, ROLE_VIEWER)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default=ROLE_VIEWER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Bumped on logout and on a password change; a session token is only accepted while its signed
    # version matches, so those tokens are revoked before their expiry.
    session_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Login throttling: consecutive failures, and the lock that follows when they pass the limit.
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
