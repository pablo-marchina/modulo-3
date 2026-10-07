from fastapi import APIRouter
from sqlalchemy import func, select

from .. import domain, planstrat
from ..deps import DbSession
from ..gates import evaluate_plans_gate, evaluate_release_gate
from ..models import ModelCard, Period, PlanMix, Potential
from ..schemas import GateOut, LayerGateOut, LayerGatesOut, MetaOut, PeriodOut

router = APIRouter(tags=["meta"])


def _distinct(db: DbSession, column: object, order: tuple[str, ...] | None = None) -> list[str]:
    values = list(db.execute(select(column).distinct()).scalars().all())
    present = [value for value in values if value]
    if order is None:
        return sorted(present)
    return domain.ordered(present, order)


def _current_period_code(db: DbSession) -> str | None:
    return db.execute(
        select(Period.period_code)
        .where(Period.is_current.is_(True))
        .order_by(Period.period_code.desc())
        .limit(1)
    ).scalars().first()


def _plans_gate(db: DbSession, period_code: str | None) -> LayerGateOut:
    """The plans layer's status for one period, over its whole slice.

    ``GET /plans`` re-grades the gate per request, so a caller that narrows to a well-covered
    municipality can see a better status than the one reported here. This is the conservative
    whole-period view a client needs before it has asked for anything.
    """
    mix_loaded = (
        db.execute(
            select(func.count())
            .select_from(PlanMix)
            .join(Period, PlanMix.period_id == Period.id)
            .where(planstrat.mix_period_id(period_code))
        ).scalar_one()
        > 0
    )

    if not mix_loaded:
        return LayerGateOut(
            **evaluate_plans_gate(
                strata=0,
                thin_strata=0,
                thin_exposure=0.0,
                served_exposure=0.0,
                period_code=period_code,
                mix_loaded=False,
            ).as_dict()
        )

    strata, thin_strata, served_exposure, thin_exposure = db.execute(
        planstrat.support_summary_query(planstrat.mix_period_id(period_code))
    ).one()

    return LayerGateOut(
        **evaluate_plans_gate(
            strata=int(strata),
            thin_strata=int(thin_strata),
            thin_exposure=float(thin_exposure),
            served_exposure=float(served_exposure),
            period_code=period_code,
            mix_loaded=True,
        ).as_dict()
    )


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
    release = evaluate_release_gate()
    return MetaOut(
        periods=periods,
        services=domain.ordered(_distinct(db, Potential.category), domain.SERVICES),
        ufs=domain.ordered(_distinct(db, Potential.sg_uf), domain.NORTH_STATES),
        age_buckets=domain.ordered(_distinct(db, Potential.age_bucket), domain.AGE_BUCKET_ORDER),
        sexes=domain.ordered(_distinct(db, Potential.sexo), domain.SEXES),
        evidence_types=list(domain.EVIDENCE_TYPES),
        prediction_origins=list(domain.PREDICTION_ORIGINS),
        models=models,
        # `gate` stays the release gate the #185/#199 frontend reads; `gates` adds the per-layer
        # statuses without breaking that shape. The operator/plan lists moved to /plans/filters.
        gate=GateOut(open=release.open, reason=release.reason, provisional=True),
        gates=LayerGatesOut(plans=_plans_gate(db, _current_period_code(db))),
    )
