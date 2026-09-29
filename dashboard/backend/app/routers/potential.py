from fastapi import APIRouter, Query, Response
from sqlalchemy import func, select

from ..deps import DbSession
from ..models import Period, Potential
from ..schemas import PotentialOut

router = APIRouter(tags=["potential"])

SEALED = "sealed_holdout"
DEFAULT_LIMIT = 25000
MAX_LIMIT = 100000


@router.get("/potential", response_model=list[PotentialOut])
def list_potential(
    db: DbSession,
    response: Response,
    period: str | None = Query(default=None),
    uf: str | None = Query(default=None),
    municipality: str | None = Query(default=None),
    service: str | None = Query(default=None),
    age: str | None = Query(default=None),
    sex: str | None = Query(default=None),
    evidence_type: str | None = Query(default=None),
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
) -> list[PotentialOut]:
    conditions = [Potential.split != SEALED]
    if period is not None:
        conditions.append(Period.period_code == period)
    if uf is not None:
        conditions.append(Potential.sg_uf == uf)
    if municipality is not None:
        conditions.append(Potential.cd_municipio == municipality)
    if service is not None:
        conditions.append(Potential.category == service)
    if age is not None:
        conditions.append(Potential.age_bucket == age)
    if sex is not None:
        conditions.append(Potential.sexo == sex)
    if evidence_type is not None:
        conditions.append(Potential.evidence_type == evidence_type)

    total = db.execute(
        select(func.count())
        .select_from(Potential)
        .join(Period, Potential.period_id == Period.id)
        .where(*conditions)
    ).scalar_one()
    response.headers["X-Total-Count"] = str(total)

    statement = (
        select(Potential, Period.period_code)
        .join(Period, Potential.period_id == Period.id)
        .where(*conditions)
        .order_by(Potential.cd_municipio, Potential.category)
        .limit(limit)
    )

    return [
        PotentialOut(
            period_code=period_code,
            cd_municipio=row.cd_municipio,
            sg_uf=row.sg_uf,
            nm_municipio=row.nm_municipio,
            category=row.category,
            age_bucket=row.age_bucket,
            sexo=row.sexo,
            exposure=row.exposure,
            claim_count=row.claim_count,
            observed_rate_per_1000=row.observed_rate_per_1000,
            predicted_rate_per_1000=row.predicted_rate_per_1000,
            evidence_type=row.evidence_type,
            model_id=row.model_id,
        )
        for row, period_code in db.execute(statement).all()
    ]
