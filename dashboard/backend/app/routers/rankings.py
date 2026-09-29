from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import case, func, select

from ..deps import DbSession
from ..models import Period, Potential
from ..schemas import RankingRowOut

router = APIRouter(tags=["rankings"])

LEVELS = {"city", "state"}


def _pareto_flags(rows: list[dict]) -> None:
    for candidate in rows:
        candidate["pareto"] = True
        for other in rows:
            if other is candidate:
                continue
            dominates = (
                other["observed_rate_per_1000"] >= candidate["observed_rate_per_1000"]
                and other["exposure"] >= candidate["exposure"]
                and (
                    other["observed_rate_per_1000"] > candidate["observed_rate_per_1000"]
                    or other["exposure"] > candidate["exposure"]
                )
            )
            if dominates:
                candidate["pareto"] = False
                break


@router.get("/rankings", response_model=list[RankingRowOut])
def get_rankings(
    db: DbSession,
    level: str = Query(default="city"),
    service: str | None = Query(default=None),
    period: str | None = Query(default=None),
    top_n: int | None = Query(default=None, ge=1),
    pareto: bool = Query(default=False),
) -> list[RankingRowOut]:
    if level not in LEVELS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"level must be one of {sorted(LEVELS)}")

    exposure = func.sum(Potential.exposure)
    claims = func.sum(Potential.claim_count)
    predicted = func.sum(Potential.predicted_rate_per_1000 * Potential.exposure)
    predicted_exposure = func.sum(
        case((Potential.predicted_rate_per_1000.is_not(None), Potential.exposure), else_=0)
    )

    if level == "city":
        columns = [Potential.cd_municipio, Potential.sg_uf, func.max(Potential.nm_municipio)]
        grouping = [Potential.cd_municipio, Potential.sg_uf]
    else:
        columns = [func.min(Potential.cd_municipio), Potential.sg_uf, func.max(Potential.nm_municipio)]
        grouping = [Potential.sg_uf]

    statement = (
        select(*columns, exposure, claims, predicted, predicted_exposure)
        .join(Period, Potential.period_id == Period.id)
        .group_by(*grouping)
    )
    statement = (
        statement.where(Period.period_code == period)
        if period is not None
        else statement.where(Period.is_current.is_(True))
    )
    if service is not None:
        statement = statement.where(Potential.category == service)

    rows: list[dict] = []
    for (
        cd_municipio,
        sg_uf,
        nm_municipio,
        total_exposure,
        total_claims,
        predicted_sum,
        predicted_exposure_sum,
    ) in db.execute(statement).all():
        if not total_exposure:
            continue
        expected_events = (predicted_sum or 0.0) / 1000.0
        rows.append(
            {
                "level": level,
                "sg_uf": sg_uf,
                "cd_municipio": None if level == "state" else cd_municipio,
                "nm_municipio": None if level == "state" else nm_municipio,
                "service": service,
                "measure": (
                    "service_event_equivalents" if service is None else "service_rate_per_1000"
                ),
                "exposure": int(total_exposure),
                "observed_rate_per_1000": total_claims / total_exposure * 1000,
                "predicted_rate_per_1000": (
                    predicted_sum / predicted_exposure_sum if predicted_exposure_sum else None
                ),
                "expected_events": expected_events,
                "rank": 0,
                "pareto": False,
            }
        )

    rows.sort(key=lambda row: row["expected_events"], reverse=True)
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    _pareto_flags(rows)

    if pareto:
        rows = [row for row in rows if row["pareto"]]
    if top_n is not None:
        rows = rows[:top_n]

    return [RankingRowOut(**row) for row in rows]
