from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..confidentiality import PartnerConfidentialError, assert_public_columns
from ..deps import DbSession, require_api_key
from ..models import Period, Potential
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
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, error.errors()
            ) from error
        grain = (row.cd_municipio, row.category, row.age_bucket, row.sexo)
        if grain in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"duplicate grain row in payload: {grain}",
            )
        seen.add(grain)
        validated.append(row)

    is_first = db.execute(select(func.count(Period.id))).scalar_one() == 0
    period = Period(
        period_code=payload.period_code,
        label=payload.label,
        reference_month=payload.reference_month,
        source=payload.source,
        is_current=is_first,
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
                evidence_type=row.evidence_type,
                model_id=row.model_id,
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
