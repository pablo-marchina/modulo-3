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

    conditions = []
    if period is not None:
        conditions.append(Period.period_code == period)
    else:
        conditions.append(Period.is_current.is_(True))
    if service is not None:
        conditions.append(Potential.category == service)

    # Exposure is counted once per (municipality, age bucket, sex): the real table repeats the
    # same beneficiary count across the five services, so summing it per service would count the
    # same beneficiaries five times. `max` collapses that repetition.
    units = (
        select(
            Potential.cd_municipio.label("cd_municipio"),
            Potential.sg_uf.label("sg_uf"),
            func.max(Potential.exposure).label("exposure"),
        )
        .join(Period, Potential.period_id == Period.id)
        .where(*conditions)
        .group_by(
            Potential.cd_municipio, Potential.sg_uf, Potential.age_bucket, Potential.sexo
        )
        .subquery()
    )
    if level == "city":
        exposure_statement = select(
            units.c.cd_municipio, units.c.sg_uf, func.sum(units.c.exposure)
        ).group_by(units.c.cd_municipio, units.c.sg_uf)
    else:
        exposure_statement = select(units.c.sg_uf, func.sum(units.c.exposure)).group_by(
            units.c.sg_uf
        )
    exposure_by_key = {row[:-1]: row[-1] for row in db.execute(exposure_statement).all()}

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
        select(*columns, claims, predicted, predicted_exposure)
        .join(Period, Potential.period_id == Period.id)
        .where(*conditions)
        .group_by(*grouping)
    )

    rows: list[dict] = []
    for (
        cd_municipio,
        sg_uf,
        nm_municipio,
        total_claims,
        predicted_sum,
        predicted_exposure_sum,
    ) in db.execute(statement).all():
        key = (sg_uf,) if level == "state" else (cd_municipio, sg_uf)
        unique_exposure = exposure_by_key.get(key)
        if not unique_exposure:
            continue
        rows.append(
            {
                "level": level,
                "sg_uf": sg_uf,
                "cd_municipio": None if level == "state" else cd_municipio,
                "nm_municipio": None if level == "state" else nm_municipio,
                "service": service,
                "measure": (
                    "service_event_equivalents"
                    if service is None
                    else "service_expected_events"
                ),
                "exposure": int(unique_exposure),
                "observed_rate_per_1000": total_claims / unique_exposure * 1000,
                "predicted_rate_per_1000": (
                    predicted_sum / predicted_exposure_sum if predicted_exposure_sum else None
                ),
                "expected_events": (predicted_sum or 0.0) / 1000.0,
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
