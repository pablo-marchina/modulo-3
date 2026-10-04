"""Load the canonical July 2025 scored outputs into the dashboard store.

Run with the loader environment, which carries pandas and scikit-learn:

    pixi run -e dashboard-load dashboard-load-neon

Reads the V2 table and scores every row with the merged ``src/final_model/scoring.py`` path while
keeping the prediction origins truthful: development rows are scored out of fold
(``OOF_DEVELOPMENT``, municipality-grouped folds from ``evaluation_benchmark``) and sealed-holdout
rows are scored by a rate table fit on the development municipalities only
(``SEALED_HOLDOUT``). Both paths keep the full scoring contract (support, fallback level,
out-of-support flag). The load is idempotent by delete-and-reinsert per period, so a re-run leaves
one copy.

The loader runs in the ``dashboard-load`` environment; pandas and scikit-learn are imported lazily
inside :func:`read_frame` and :func:`score_operational`. The served request path now scores uploads
too, so the ``dashboard`` environment also carries pandas and scikit-learn.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parents[1]
for _path in (
    str(BACKEND_DIR),
    str(REPO_ROOT),
    str(REPO_ROOT / "src"),
    str(REPO_ROOT / "src" / "evaluation"),
):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from sqlalchemy import delete, select, update

from app.confidentiality import assert_public_columns, assert_public_path
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.ingest import month_label
from app.models import Period, Potential, Segment
from app.seed import seed_model_cards

PERIOD_CODE = "202507"
REFERENCE_MONTH = date(2025, 7, 1)
DEFAULT_MODEL_ID = "stratified_rate_benchmark"
MODEL_VERSION = "202507"
SEALED_ORIGIN = "SEALED_HOLDOUT"
DEVELOPMENT_ORIGIN = "OOF_DEVELOPMENT"
DEFAULT_TABLE = REPO_ROOT / "data" / "interim" / "modeling_dataset_v2_202507.csv"
DEFAULT_EXPOSURE = REPO_ROOT / "data" / "interim" / "beneficiary_exposure_north_202507.csv"


def read_frame(table_path=DEFAULT_TABLE, exposure_path=DEFAULT_EXPOSURE):
    import pandas as pd

    assert_public_path(table_path)
    frame = pd.read_csv(table_path)
    if "split" not in frame.columns:
        raise KeyError(f"{table_path} has no 'split' column")
    assert_public_columns(frame.columns)
    frame = frame.copy()
    frame["nm_municipio"] = None

    exposure_path = Path(exposure_path)
    assert_public_path(exposure_path)
    if exposure_path.exists():
        names = (
            pd.read_csv(exposure_path, usecols=["CD_MUNICIPIO", "NM_MUNICIPIO"])
            .dropna()
            .drop_duplicates("CD_MUNICIPIO")
            .set_index("CD_MUNICIPIO")["NM_MUNICIPIO"]
        )
        frame["nm_municipio"] = frame["CD_MUNICIPIO_BENEFICIARIO"].map(names)
    return frame


def score_operational(frame):
    """Score `frame`, keeping prediction origins truthful and the scoring contract intact.

    Development rows get out-of-fold predictions: each municipality-grouped fold fits the stratum
    table on its training rows and predicts the held-out rows, so no development row is scored by
    a model that saw it. Sealed rows are predicted by a table fit on the development municipalities
    only, so ``SEALED_HOLDOUT`` means what it says. The returned frame carries the scored rows
    (all nine contract columns) alongside the input columns.
    """
    import pandas as pd

    from final_model.scoring import (
        CONTRACT_COLUMNS,
        EXPOSURE_COLUMN,
        TARGET_COLUMN,
        fit_rate_table,
        predict,
    )
    from evaluation_benchmark import GROUP_COLUMN, SPLIT_COLUMN, grouped_oof_evaluation

    frame = frame.reset_index(drop=True)
    sealed_mask = frame[SPLIT_COLUMN].astype(str) == "sealed_holdout"
    # Keep the original frame positions: sealed rows are interleaved, not appended, so the
    # development and sealed pieces must be recombined by position, not by a fresh RangeIndex.
    sealed_positions = frame.index[sealed_mask]
    development_positions = frame.index[~sealed_mask]
    development = frame.loc[~sealed_mask].reset_index(drop=True)
    sealed = frame.loc[sealed_mask].reset_index(drop=True)

    pieces = []

    if len(development):
        fold_outputs = []

        def fit_predict(train_idx, val_idx):
            model = fit_rate_table(
                development.iloc[train_idx], model_version=MODEL_VERSION
            )
            train_scored = predict(
                development.iloc[train_idx], model, prediction_origin=DEVELOPMENT_ORIGIN
            )
            val_scored = predict(
                development.iloc[val_idx], model, prediction_origin=DEVELOPMENT_ORIGIN
            )
            val_scored = val_scored.copy()
            val_scored.index = development_positions[val_idx]
            fold_outputs.append(val_scored)
            return (
                train_scored["predicted_rate_per_1000"].to_numpy(),
                val_scored["predicted_rate_per_1000"].to_numpy(),
            )

        grouped_oof_evaluation(
            fit_predict,
            development[TARGET_COLUMN],
            development[GROUP_COLUMN],
            development[EXPOSURE_COLUMN],
            split=development[SPLIT_COLUMN],
        )
        pieces.append(pd.concat(fold_outputs).sort_index())

    if len(sealed):
        model = fit_rate_table(development, model_version=MODEL_VERSION)
        sealed_scored = predict(sealed, model, prediction_origin=SEALED_ORIGIN).copy()
        sealed_scored.index = sealed_positions
        pieces.append(sealed_scored)

    scored = pd.concat(pieces).sort_index()
    return pd.concat([frame, scored[CONTRACT_COLUMNS]], axis=1)


def rows_from_frame(frame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        name = getattr(record, "nm_municipio", None)
        exposure = int(record.QT_BENEFICIARIO_ATIVO)
        predicted = float(record.predicted_rate_per_1000)
        sealed = str(record.split) == "sealed_holdout"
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
                "predicted_rate_per_1000": predicted,
                "predicted_expected_events": predicted / 1000.0 * exposure,
                "observed_evidence_type": "OBSERVED",
                "predicted_evidence_type": str(record.evidence_type),
                "prediction_origin": str(record.prediction_origin),
                "model_version": str(record.model_version),
                "training_support_n": int(record.training_support_n),
                "training_support_exposure": float(record.training_support_exposure),
                "fallback_level": str(record.fallback_level),
                "out_of_support_flag": bool(record.out_of_support_flag),
                "split": "sealed_holdout" if sealed else "development",
            }
        )
    return rows


def load_into(
    session,
    rows,
    period_code=PERIOD_CODE,
    reference_month=REFERENCE_MONTH,
    source="ans",
    model_id=DEFAULT_MODEL_ID,
) -> int:
    seed_model_cards(session)
    period = session.execute(
        select(Period).where(Period.period_code == period_code)
    ).scalar_one_or_none()
    if period is None:
        period = Period(
            period_code=period_code,
            label=month_label(period_code),
            reference_month=reference_month,
            source=source,
            is_current=True,
        )
        session.add(period)
        session.flush()
    else:
        period.source = source
        period.is_current = True
    # A loaded month is the newest reference month: demote every other period so the current
    # period is unique, the way the upload path already does.
    session.execute(update(Period).where(Period.id != period.id).values(is_current=False))

    # Replace the period wholesale. Deleting the synthetic segments too means a local SQLite
    # database seeded with the fixture does not keep synthetic segmentation attached to a period
    # that the loader has just relabelled as real ANS data.
    session.execute(delete(Potential).where(Potential.period_id == period.id))
    session.execute(delete(Segment).where(Segment.period_id == period.id))
    for row in rows:
        session.add(Potential(period_id=period.id, model_id=model_id, **row))
    session.commit()
    return len(rows)


def main() -> None:
    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())
    frame = score_operational(read_frame())
    rows = rows_from_frame(frame)
    session = get_session_factory()()
    try:
        loaded = load_into(session, rows)
    finally:
        session.close()
    print(f"loaded {loaded} rows into the dashboard store")


if __name__ == "__main__":
    main()
