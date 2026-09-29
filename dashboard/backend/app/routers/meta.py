from fastapi import APIRouter
from sqlalchemy import select

from ..deps import DbSession
from ..gates import evaluate_release_gate
from ..models import ModelCard, Period, Potential
from ..schemas import GateOut, MetaOut, PeriodOut

router = APIRouter(tags=["meta"])


def _distinct(db: DbSession, column: object) -> list[str]:
    statement = (
        select(column)
        .where(Potential.split != "sealed_holdout")
        .distinct()
        .order_by(column)
    )
    return [value for value in db.execute(statement).scalars().all() if value]


@router.get("/meta", response_model=MetaOut)
def get_meta(db: DbSession) -> MetaOut:
    periods = [
        PeriodOut(
            period_code=period.period_code,
            label=period.label,
            reference_month=period.reference_month,
            source=period.source,
            is_current=period.is_current,
        )
        for period in db.execute(select(Period).order_by(Period.period_code)).scalars()
    ]
    models = list(db.execute(select(ModelCard.model_id).order_by(ModelCard.model_id)).scalars())
    gate = evaluate_release_gate()
    return MetaOut(
        periods=periods,
        services=_distinct(db, Potential.category),
        ufs=_distinct(db, Potential.sg_uf),
        age_buckets=_distinct(db, Potential.age_bucket),
        sexes=_distinct(db, Potential.sexo),
        evidence_types=_distinct(db, Potential.evidence_type),
        models=models,
        gate=GateOut(open=gate.open, reason=gate.reason),
    )
