from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from ..confidentiality import PartnerConfidentialError, assert_public_columns
from ..deps import DbSession, require_api_key
from ..models import ModelCard, Period, Potential
from ..schemas import DatasetCreate, DatasetCreated, DatasetRow

router = APIRouter(tags=["datasets"])

SEALED = "sealed_holdout"


@router.post(
    "/datasets",
    response_model=DatasetCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
def create_dataset(payload: DatasetCreate, db: DbSession) -> DatasetCreated:
    existing = db.execute(
        select(Period).where(Period.period_code == payload.period_code)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"period {payload.period_code} already exists",
        )

    known_models = set(db.execute(select(ModelCard.model_id)).scalars().all())
    validated: list[DatasetRow] = []
    seen: set[tuple[str, str, str, str]] = set()
    for raw in payload.rows:
        try:
            assert_public_columns(raw.keys())
        except PartnerConfidentialError as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)
            ) from error
        if raw.get("split") == SEALED:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "sealed_holdout rows cannot be ingested through /datasets",
            )
        try:
            row = DatasetRow.model_validate(raw)
        except ValidationError as error:
            details = [
                {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
                for item in error.errors()
            ]
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, details
            ) from error
        if row.model_id is not None and row.model_id not in known_models:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unknown model_id {row.model_id!r}",
            )
        grain = (row.cd_municipio, row.category, row.age_bucket, row.sexo)
        if grain in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"duplicate grain row in payload: {grain}",
            )
        seen.add(grain)
        validated.append(row)

    latest = db.execute(select(func.max(Period.reference_month))).scalar_one_or_none()
    is_current = latest is None or payload.reference_month >= latest
    if is_current:
        db.execute(update(Period).values(is_current=False))
    period = Period(
        period_code=payload.period_code,
        label=payload.label,
        reference_month=payload.reference_month,
        source=payload.source,
        is_current=is_current,
    )
    db.add(period)
    db.flush()

    for row in validated:
        db.add(
            Potential(
                period_id=period.id,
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
                predicted_expected_events=row.predicted_expected_events,
                observed_evidence_type=row.observed_evidence_type,
                predicted_evidence_type=row.predicted_evidence_type,
                prediction_origin=row.prediction_origin,
                model_id=row.model_id,
                model_version=row.model_version,
                split="development",
            )
        )
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "dataset conflicts with an existing period or grain",
        ) from error
    return DatasetCreated(period_code=period.period_code, rows_ingested=len(validated))
