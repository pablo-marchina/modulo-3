from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from .. import domain
from ..deps import DbSession, require_upload_authorized
from ..ingest import DEFAULT_MODEL_VERSION, IngestError, PeriodExistsError, ingest_csv
from ..schemas import DatasetCreated

router = APIRouter(tags=["datasets"])

SOURCES = ("ans", "synthetic")


@router.post(
    "/datasets",
    response_model=DatasetCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_upload_authorized)],
)
def create_dataset(
    db: DbSession,
    file: UploadFile = File(...),
    label: str | None = Form(default=None),
    source: str = Form(default="ans"),
    model_version: str = Form(default=DEFAULT_MODEL_VERSION),
    prediction_origin: str | None = Form(default=None),
) -> DatasetCreated:
    if source not in SOURCES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"source must be one of {SOURCES}",
        )
    if prediction_origin is not None and prediction_origin not in domain.PREDICTION_ORIGINS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"prediction_origin must be one of {domain.PREDICTION_ORIGINS}",
        )

    # a plain def: FastAPI runs it in the threadpool, so the pandas fit and the write do not block
    # the event loop while the upload is being processed
    data = file.file.read()
    try:
        period_code, rows_ingested = ingest_csv(
            db,
            data,
            model_version=model_version,
            prediction_origin=prediction_origin,
            label=label,
            source=source,
        )
    except PeriodExistsError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error
    except IngestError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, error.errors
        ) from error

    return DatasetCreated(period_code=period_code, rows_ingested=rows_ingested)
