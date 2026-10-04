from fastapi import APIRouter, Query
from sqlalchemy import select

from ..deps import DbSession
from ..models import Period, Segment
from ..schemas import SegmentOut

router = APIRouter(tags=["segments"])


@router.get("/segments", response_model=list[SegmentOut])
def list_segments(
    db: DbSession,
    period: str | None = Query(default=None),
) -> list[SegmentOut]:
    statement = (
        select(Segment, Period.period_code)
        .join(Period, Segment.period_id == Period.id)
        .order_by(Segment.cluster_id, Segment.cd_municipio)
    )
    if period is not None:
        statement = statement.where(Period.period_code == period)

    return [
        SegmentOut(
            period_code=period_code,
            cd_municipio=row.cd_municipio,
            sg_uf=row.sg_uf,
            cluster_id=row.cluster_id,
            cluster_label=row.cluster_label,
            feature_vector=row.feature_vector,
            exposure=row.exposure,
        )
        for row, period_code in db.execute(statement).all()
    ]
