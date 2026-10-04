from fastapi import APIRouter, Query
from sqlalchemy import select

from ..deps import DbSession
from ..models import ModelCard
from ..schemas import ModelCardOut

router = APIRouter(tags=["model"])


@router.get("/model", response_model=list[ModelCardOut])
def list_models(
    db: DbSession,
    model_id: str | None = Query(default=None),
) -> list[ModelCardOut]:
    statement = select(ModelCard).order_by(ModelCard.model_id)
    if model_id is not None:
        statement = statement.where(ModelCard.model_id == model_id)
    return [
        ModelCardOut.model_validate(card, from_attributes=True)
        for card in db.execute(statement).scalars().all()
    ]
