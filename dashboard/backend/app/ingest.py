"""Shared ingest path for a new reference month: validate, score, write.

Both ``POST /datasets`` and the ``upload_month.py`` CLI call :func:`ingest_csv`, so the two
cannot drift. The CSV is the V2 modeling shape plus a ``reference_month`` column:

    CD_MUNICIPIO_BENEFICIARIO, SG_UF_BENEFICIARIO, category, age_bucket, SEXO,
    QT_BENEFICIARIO_ATIVO, claim_count, rate_per_1000, reference_month
    (optional: nm_municipio, rate_per_link)

Validated: the required columns are present; the file holds one ``reference_month``; exposure is
non-negative; services, age buckets, sexes and states are in the known domain; there are no
duplicate (municipality, service, age bucket, sex) keys; and no ``PARTNER_CONFIDENTIAL`` column
is present. Errors name the column, the row and the rule.

The scored rows come from ``src/final_model/scoring.py`` (the operational fit), never a
reimplementation. ``prediction_origin`` defaults from the month itself: a month inside the
out-of-time test window is scored ``OUT_OF_TIME``, anything else ``OPERATIONAL``.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from . import domain
from .confidentiality import PartnerConfidentialError, assert_public_columns

# scoring lives in src/final_model plus src/evaluation; make them importable when the whole
# repository is present (local and CI). A dashboard-only deployment must ship src/ too.
_REPO_ROOT = Path(__file__).resolve().parents[3]
for _path in (str(_REPO_ROOT), str(_REPO_ROOT / "src")):
    if Path(_path).exists() and _path not in sys.path:
        sys.path.insert(0, _path)

MUNICIPIO = "CD_MUNICIPIO_BENEFICIARIO"
STATE = "SG_UF_BENEFICIARIO"
EXPOSURE = "QT_BENEFICIARIO_ATIVO"
CLAIM = "claim_count"
RATE = "rate_per_1000"
MONTH = "reference_month"
NAME = "nm_municipio"
SPLIT = "split"
SEALED = "sealed_holdout"

REQUIRED_COLUMNS = (MUNICIPIO, STATE, "category", "age_bucket", "SEXO", EXPOSURE, CLAIM, RATE, MONTH)
OPTIONAL_COLUMNS = (NAME, "rate_per_link")
DEFAULT_MODEL_ID = "stratified_rate_benchmark"
DEFAULT_MODEL_VERSION = "rate_table"

RATE_SCALE = 1000.0


class IngestError(ValueError):
    """A readable, multi-line reason the upload was rejected."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


class PeriodExistsError(ValueError):
    def __init__(self, period_code: str) -> None:
        super().__init__(f"period {period_code} already exists")
        self.period_code = period_code


def normalize_month(value) -> str:
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    if len(digits) != 6:
        raise ValueError(f"reference_month {value!r} is not a YYYYMM month")
    month = int(digits[4:])
    if not 1 <= month <= 12:
        raise ValueError(f"reference_month {value!r} has an invalid month")
    if int(digits[:4]) < 1900:
        raise ValueError(f"reference_month {value!r} has an implausible year")
    return digits


def month_label(period_code: str) -> str:
    return date(int(period_code[:4]), int(period_code[4:]), 1).strftime("%B %Y")


def read_frame(data: bytes):
    import pandas as pd

    try:
        # the municipality and month are identifiers, not measures: read them as text so a
        # leading zero is never dropped and the month is never coerced to a float
        return pd.read_csv(pd.io.common.BytesIO(data), dtype={MUNICIPIO: "string", MONTH: "string"})
    except Exception as error:  # noqa: BLE001 - surface any parse failure readably
        raise IngestError([f"could not read the CSV: {error}"]) from error


def _row_numbers(mask) -> str:
    rows = [int(position) + 2 for position in mask.to_numpy().nonzero()[0]]
    head = ", ".join(str(row) for row in rows[:5])
    return f"rows {head}" + (", ..." if len(rows) > 5 else "")


def validate_frame(frame) -> tuple[object, str]:
    import pandas as pd

    errors: list[str] = []

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise IngestError([f"missing required column(s): {', '.join(missing)}"])

    if len(frame) == 0:
        raise IngestError([f"the file has no data rows; {MONTH} must name one month"])

    try:
        assert_public_columns(frame.columns)
    except PartnerConfidentialError as error:
        errors.append(str(error))

    try:
        months = frame[MONTH].map(lambda value: normalize_month(value))
    except Exception as error:  # noqa: BLE001
        errors.append(f"{MONTH} is invalid: {error}")
        raise IngestError(errors) from error
    distinct = sorted(set(months))
    if len(distinct) != 1:
        errors.append(
            f"the file must hold a single reference_month, found {len(distinct)}: {distinct[:6]}"
        )
    period_code = distinct[0] if len(distinct) == 1 else None

    # exposure and claim_count are counts, so they must be whole and non-negative; accepting a
    # fractional value would be silently truncated on write and break the rate invariant
    for column in (EXPOSURE, CLAIM):
        values = pd.to_numeric(frame[column], errors="coerce")
        if values.isna().any():
            errors.append(f"{column} has non-numeric values at {_row_numbers(values.isna())}")
        negative = values < 0
        if negative.any():
            errors.append(f"{column} is negative at {_row_numbers(negative)}")
        fractional = values.notna() & (values % 1 != 0)
        if fractional.any():
            errors.append(f"{column} must be a whole number at {_row_numbers(fractional)}")

    exposure = pd.to_numeric(frame[EXPOSURE], errors="coerce")
    claim = pd.to_numeric(frame[CLAIM], errors="coerce")
    rate = pd.to_numeric(frame[RATE], errors="coerce")
    if rate.isna().any():
        errors.append(f"{RATE} has non-numeric values at {_row_numbers(rate.isna())}")
    if (rate.dropna() < 0).any():
        errors.append(f"{RATE} is negative at {_row_numbers(rate.dropna() < 0)}")
    elif exposure.notna().all() and claim.notna().all():
        positive = exposure > 0
        expected = claim / exposure.where(positive) * RATE_SCALE
        mismatch = positive & ((rate - expected).abs() > 1e-3)
        if mismatch.any():
            errors.append(
                f"{RATE} does not match {CLAIM} / {EXPOSURE} * 1000 at {_row_numbers(mismatch)}"
            )

    checks = (
        (STATE, domain.NORTH_STATES, "state"),
        ("category", domain.SERVICES, "service"),
        ("age_bucket", domain.AGE_BUCKET_ORDER, "age bucket"),
        ("SEXO", domain.SEXES, "sex"),
    )
    for column, allowed, label in checks:
        invalid = ~frame[column].isin(allowed)
        if invalid.any():
            bad = sorted(set(frame.loc[invalid, column].astype(str)))
            errors.append(f"unknown {label} in {column} at {_row_numbers(invalid)}: {bad[:6]}")

    if SPLIT in frame.columns:
        sealed = frame[SPLIT].astype(str) == SEALED
        if sealed.any():
            errors.append(f"{SPLIT} carries sealed_holdout rows at {_row_numbers(sealed)}")

    keys = frame[[MUNICIPIO, "category", "age_bucket", "SEXO"]]
    duplicated = keys.duplicated(keep=False)
    if duplicated.any():
        sample = keys[duplicated].drop_duplicates().head(4).to_dict("records")
        errors.append(
            f"duplicate (municipality, service, age bucket, sex) keys at "
            f"{_row_numbers(duplicated)}: {sample}"
        )

    if errors:
        raise IngestError(errors)
    return frame, period_code


def score_frame(frame, model_version: str, prediction_origin: str):
    import numpy as np

    from final_model.scoring import fit_rate_table, predict

    scoring_frame = frame.copy()
    scoring_frame[EXPOSURE] = frame[EXPOSURE].to_numpy(dtype=float)
    scoring_frame[RATE] = frame[RATE].to_numpy(dtype=float)
    try:
        model = fit_rate_table(scoring_frame, model_version=model_version, operational=True)
        scored = predict(scoring_frame, model, prediction_origin=prediction_origin)
    except Exception as error:  # noqa: BLE001 - the scoring contract raises its own checks
        raise IngestError([f"scoring failed: {error}"]) from error

    for column in scored.columns:
        frame[column] = np.asarray(scored[column])
    return frame


def pd_api_is_missing(value) -> bool:
    import pandas as pd

    return bool(pd.isna(value))


def build_rows(frame, source: str = "ans") -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        name = getattr(record, NAME, None)
        # pandas may render a missing cell as the float NaN; keep that as a null name
        if name is not None and pd_api_is_missing(name):
            name = None
        exposure = int(record.QT_BENEFICIARIO_ATIVO)
        rows.append(
            {
                "cd_municipio": str(record.CD_MUNICIPIO_BENEFICIARIO),
                "sg_uf": str(record.SG_UF_BENEFICIARIO),
                "nm_municipio": None if name is None else str(name),
                "category": str(record.category),
                "age_bucket": str(record.age_bucket),
                "sexo": str(record.SEXO),
                "exposure": exposure,
                "claim_count": int(record.claim_count),
                "observed_rate_per_1000": float(record.rate_per_1000),
                "predicted_rate_per_1000": float(record.predicted_rate_per_1000),
                "predicted_expected_events": float(record.predicted_expected_events),
                "observed_evidence_type": "OBSERVED",
                "predicted_evidence_type": str(record.evidence_type),
                "prediction_origin": str(record.prediction_origin),
                "model_version": str(record.model_version),
                "training_support_n": int(record.training_support_n),
                "training_support_exposure": float(record.training_support_exposure),
                "fallback_level": str(record.fallback_level),
                "out_of_support_flag": bool(record.out_of_support_flag),
                "split": "development",
            }
        )
    return rows


def ingest_csv(
    session,
    data: bytes,
    *,
    model_version: str = DEFAULT_MODEL_VERSION,
    prediction_origin: str | None = None,
    label: str | None = None,
    source: str = "ans",
    model_id: str = DEFAULT_MODEL_ID,
) -> tuple[str, int]:
    from sqlalchemy import func, select, update

    from .models import Period, Potential
    from .seed import seed_model_cards

    frame, period_code = validate_frame(read_frame(data))

    if session.execute(
        select(Period).where(Period.period_code == period_code)
    ).scalar_one_or_none() is not None:
        raise PeriodExistsError(period_code)

    if prediction_origin is None:
        prediction_origin = domain.default_prediction_origin(period_code)
    if prediction_origin not in domain.PREDICTION_ORIGINS:
        raise IngestError(
            [f"prediction_origin must be one of {domain.PREDICTION_ORIGINS}, got {prediction_origin!r}"]
        )

    scored = score_frame(frame, model_version, prediction_origin)
    rows = build_rows(scored, source=source)

    seed_model_cards(session)
    reference_month = date(int(period_code[:4]), int(period_code[4:]), 1)

    # the newest reference month is the current one; an older month is stored but not promoted
    latest = session.execute(select(func.max(Period.reference_month))).scalar_one_or_none()
    is_current = latest is None or reference_month >= latest

    period = Period(
        period_code=period_code,
        label=label or month_label(period_code),
        reference_month=reference_month,
        source=source,
        is_current=is_current,
    )
    session.add(period)
    session.flush()

    if is_current:
        session.execute(update(Period).where(Period.id != period.id).values(is_current=False))

    for row in rows:
        session.add(Potential(period_id=period.id, model_id=model_id, **row))
    session.commit()
    return period_code, len(rows)
