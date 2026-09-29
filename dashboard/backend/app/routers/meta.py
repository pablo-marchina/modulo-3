from fastapi import APIRouter
from sqlalchemy import select

from .. import domain
from ..deps import DbSession
from ..gates import evaluate_release_gate
from ..models import ModelCard, Period, Potential
from ..schemas import GateOut, MetaOut, PeriodOut

router = APIRouter(tags=["meta"])


def _distinct(db: DbSession, column: object, order: tuple[str, ...] | None = None) -> list[str]:
    values = list(db.execute(select(column).distinct()).scalars().all())
    present = [value for value in values if value]
    if order is None:
        return sorted(present)
    return domain.ordered(present, order)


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
        services=domain.ordered(_distinct(db, Potential.category), domain.SERVICES),
        ufs=domain.ordered(_distinct(db, Potential.sg_uf), domain.NORTH_STATES),
        age_buckets=domain.ordered(_distinct(db, Potential.age_bucket), domain.AGE_BUCKET_ORDER),
        sexes=domain.ordered(_distinct(db, Potential.sexo), domain.SEXES),
        evidence_types=list(domain.EVIDENCE_TYPES),
        prediction_origins=list(domain.PREDICTION_ORIGINS),
        models=models,
        gate=GateOut(open=gate.open, reason=gate.reason, provisional=True),
    )
