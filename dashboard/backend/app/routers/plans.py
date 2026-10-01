from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from ..deps import DbSession, require_gate
from ..gates import GateStatus
from ..models import Period, PlanCity
from ..schemas import PlanCityOut

router = APIRouter(tags=["plans"])


@router.get("/plans", response_model=list[PlanCityOut])
def list_plans(
    db: DbSession,
    gate: GateStatus = Depends(require_gate),
    period: str | None = Query(default=None),
) -> list[PlanCityOut]:
    statement = (
        select(PlanCity, Period.period_code)
        .join(Period, PlanCity.period_id == Period.id)
        .order_by(PlanCity.rank)
    )
    if period is not None:
        statement = statement.where(Period.period_code == period)

    return [
        PlanCityOut(
            period_code=period_code,
            cd_municipio=row.cd_municipio,
            sg_uf=row.sg_uf,
            nm_municipio=row.nm_municipio,
            tier=row.tier,
            score=row.score,
            rank=row.rank,
            recommended_service=row.recommended_service,
            rationale=row.rationale,
            model_id=row.model_id,
        )
        for row, period_code in db.execute(statement).all()
    ]
