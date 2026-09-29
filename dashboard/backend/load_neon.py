"""Load the canonical July 2025 scored outputs into the dashboard store.

Run with the loader environment, which carries pandas and scikit-learn:

    pixi run -e dashboard-load dashboard-load-neon

Reads the V2 table, keeps development rows only (sealed rows never reach Neon), scores
them with the ART-7 stratified-rate benchmark (switching to ``src/final_model/scoring.py``
once it is merged) and upserts them idempotently.

The served request path must not import pandas or scikit-learn, so those imports are lazy
and live only inside :func:`read_development_frame` and :func:`score_development`.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parents[1]
for _path in (str(BACKEND_DIR), str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from sqlalchemy import delete, select

from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.models import Period, Potential
from app.seed import seed_model_cards

PERIOD_CODE = "202507"
REFERENCE_MONTH = date(2025, 7, 1)
DEFAULT_MODEL_ID = "stratified_rate_benchmark"
DEFAULT_TABLE = REPO_ROOT / "data" / "interim" / "modeling_dataset_v2_202507.csv"
DEFAULT_EXPOSURE = REPO_ROOT / "data" / "interim" / "beneficiary_exposure_north_202507.csv"


def read_development_frame(table_path=DEFAULT_TABLE, exposure_path=DEFAULT_EXPOSURE):
    import pandas as pd

    frame = pd.read_csv(table_path)
    if "split" not in frame.columns:
        raise KeyError(f"{table_path} has no 'split' column")
    development = frame[frame["split"] == "development"].copy()
    if development.empty:
        raise ValueError(f"{table_path} has no development rows")
    development["nm_municipio"] = None

    exposure_path = Path(exposure_path)
    if exposure_path.exists():
        names = (
            pd.read_csv(exposure_path, usecols=["CD_MUNICIPIO", "NM_MUNICIPIO"])
            .dropna()
            .drop_duplicates("CD_MUNICIPIO")
            .set_index("CD_MUNICIPIO")["NM_MUNICIPIO"]
        )
        development["nm_municipio"] = development["CD_MUNICIPIO_BENEFICIARIO"].map(names)
    return development


def score_development(frame):
    try:
        from final_model.scoring import fit_rate_table, predict
    except ImportError:
        from evaluation.evaluation_benchmark import (
            fit_stratified_rate_benchmark,
            predict_stratified_rate_benchmark,
        )

        table = fit_stratified_rate_benchmark(frame)
        return frame.assign(
            predicted_rate_per_1000=predict_stratified_rate_benchmark(table, frame)
        )

    model = fit_rate_table(frame)
    scored = predict(frame, model)
    return frame.assign(predicted_rate_per_1000=scored["predicted_rate_per_1000"])


def rows_from_frame(frame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        name = getattr(record, "nm_municipio", None)
        rows.append(
            {
                "cd_municipio": str(record.CD_MUNICIPIO_BENEFICIARIO),
                "sg_uf": str(record.SG_UF_BENEFICIARIO),
                "nm_municipio": None if name is None else str(name),
                "category": str(record.category),
                "age_bucket": str(record.age_bucket),
                "sexo": str(record.SEXO),
                "exposure": int(record.QT_BENEFICIARIO_ATIVO),
                "claim_count": int(record.claim_count),
                "observed_rate_per_1000": float(record.rate_per_1000),
                "predicted_rate_per_1000": float(record.predicted_rate_per_1000),
                "evidence_type": "observed",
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
            label=f"{reference_month:%B %Y}",
            reference_month=reference_month,
            source=source,
            is_current=True,
        )
        session.add(period)
        session.flush()
    else:
        period.source = source
        period.is_current = True

    session.execute(delete(Potential).where(Potential.period_id == period.id))
    for row in rows:
        session.add(
            Potential(period_id=period.id, split="development", model_id=model_id, **row)
        )
    session.commit()
    return len(rows)


def main() -> None:
    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())
    frame = score_development(read_development_frame())
    rows = rows_from_frame(frame)
    session = get_session_factory()()
    try:
        loaded = load_into(session, rows)
    finally:
        session.close()
    print(f"loaded {loaded} development rows into the dashboard store")


if __name__ == "__main__":
    main()
