"""Parity between the served plan expansion and the #206 post-stratification pipeline.

``app.planstrat`` expands the loaded ``Potential``/``PlanMix`` rows in the database; #206's
``src/business/post_stratify_plan_potential.py`` runs the same rule on the census files. The two
must agree, or a figure served by ``GET /plans`` would differ from the one the #206 artifact
reports for the same data. This is a data-free check: it reuses #206's synthetic census and rate
table so it never touches ``data/``.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from business import post_stratify_plan_potential as ps  # noqa: E402

from app.db import Base  # noqa: E402
from app.models import Period, PlanMix, Potential  # noqa: E402
from app.routers.plans import _basket_totals  # noqa: E402

PERIOD = "202507"
STATES = ("AC", "RO", "AM", "PA")


def _session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def _reference_frames():
    """#206's own synthetic census, scored exactly as the pipeline scores it."""
    table = ps._synthetic_rate_table(STATES, ps.SERVICES, ps.AGE_BUCKETS, ps.SEX_LEVELS)
    census = ps._synthetic_census()
    tagged = ps.impute_missing_keys(ps.classify_missing_keys(census))
    profile = ps.build_profile_frame(tagged, ps.SERVICES)
    scored = ps.score_plan_rows(profile, table)
    return tagged, scored


def test_served_totals_match_the_206_pipeline():
    tagged, scored = _reference_frames()
    session = _session()
    try:
        period = Period(
            period_code=PERIOD,
            label=PERIOD,
            reference_month=date(2025, 7, 1),
            source="ans",
            is_current=True,
        )
        session.add(period)
        session.flush()

        # The census stratum total is the profile's exposure; the V2 table repeats it per service.
        stratum = tagged.groupby(
            ["CD_MUNICIPIO", "SG_UF", "age_bucket", "SEXO"], observed=True
        )[ps.EXPOSURE_COLUMN].sum()

        # Potential is the profile grain: exposure once, expected events summed over the plans, so
        # the served rows can only recover #206's plan totals by splitting the same numbers.
        per_service = (
            scored.groupby(
                ["CD_MUNICIPIO", "SG_UF", "category", "age_bucket", "SEXO"], observed=True
            )["predicted_expected_events"]
            .sum()
            .reset_index()
        )
        for row in per_service.itertuples(index=False):
            exposure = float(stratum.loc[(row.CD_MUNICIPIO, row.SG_UF, row.age_bucket, row.SEXO)])
            session.add(
                Potential(
                    period_id=period.id,
                    cd_municipio=row.CD_MUNICIPIO,
                    sg_uf=row.SG_UF,
                    category=row.category,
                    age_bucket=row.age_bucket,
                    sexo=row.SEXO,
                    exposure=int(exposure),
                    predicted_expected_events=float(row.predicted_expected_events),
                )
            )

        # PlanMix is the census plan-cell split, share = cell / stratum total.
        for row in tagged.itertuples(index=False):
            total = float(stratum.loc[(row.CD_MUNICIPIO, row.SG_UF, row.age_bucket, row.SEXO)])
            session.add(
                PlanMix(
                    period_id=period.id,
                    cd_municipio=row.CD_MUNICIPIO,
                    sg_uf=row.SG_UF,
                    sexo=row.SEXO,
                    age_bucket=row.age_bucket,
                    cd_operadora=row.CD_OPERADORA,
                    cd_plano=row.CD_PLANO,
                    beneficiarios=int(row.QT_BENEFICIARIO_ATIVO),
                    share=float(row.QT_BENEFICIARIO_ATIVO) / total,
                )
            )
        session.commit()

        exposure_total, expected_total = _basket_totals(
            session, [Period.period_code == PERIOD], []
        )
    finally:
        session.close()

    assert exposure_total == pytest.approx(float(tagged[ps.EXPOSURE_COLUMN].sum()))
    assert expected_total == pytest.approx(float(scored["predicted_expected_events"].sum()))
