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

It also reads the public beneficiary census and loads its operator/plan mix into ``plan_mix``,
which is what ``GET /plans`` post-stratifies against. That census is parashares data, not the
partner's market-share export, and :func:`mix_rows_from_frame` keeps the two apart. The census
exposure equals the V2 exposure in every stratum (on 202507 the V2-to-census ratio is 1.0), so a
plan's share of its stratum carries onto the modelled exposure exactly.

The loader runs in the ``dashboard-load`` environment; pandas and scikit-learn are imported lazily
inside :func:`read_frame`, :func:`score_operational` and :func:`read_exposure_mix`. The served
request path now scores uploads too, so the ``dashboard`` environment also carries pandas and
scikit-learn.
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
from app.models import Period, PlanMix, Potential, Segment
from app.seed import seed_model_cards

PERIOD_CODE = "202507"
REFERENCE_MONTH = date(2025, 7, 1)
DEFAULT_MODEL_ID = "stratified_rate_benchmark"
MODEL_VERSION = "202507"
SEALED_ORIGIN = "SEALED_HOLDOUT"
DEVELOPMENT_ORIGIN = "OOF_DEVELOPMENT"
DEFAULT_TABLE = REPO_ROOT / "data" / "interim" / "modeling_dataset_v2_202507.csv"
DEFAULT_EXPOSURE = REPO_ROOT / "data" / "interim" / "beneficiary_exposure_north_202507.csv"

CENSUS_COLUMNS = [
    "CD_MUNICIPIO",
    "CD_OPERADORA",
    "MODALIDADE_OPERADORA",
    "CD_PLANO",
    "SEXO",
    "FAIXA_ETARIA",
    "QT_BENEFICIARIO_ATIVO",
]

# The D4 prediction base (#230, `scripts/build_prediction_base.py`): Maria Clara's consolidated
# table, already scored by `scoring.py` with truthful prediction origins. The load check (#228)
# reads it to prove the served predictions match scoring.py on the full base.
PREDICTION_BASE_REL = REPO_ROOT / "outputs" / "prediction_base_202507.csv"
# Its public column names mapped onto the vocabulary `rows_from_frame` understands.
PREDICTION_BASE_RENAME = {
    "municipality_code": "CD_MUNICIPIO_BENEFICIARIO",
    "municipality_name": "nm_municipio",
    "state": "SG_UF_BENEFICIARIO",
    "service": "category",
    "sex": "SEXO",
    "exposure_active_beneficiaries": "QT_BENEFICIARIO_ATIVO",
    "observed_claim_count": "claim_count",
    "observed_rate_per_1000": "rate_per_1000",
    "predicted_evidence_type": "evidence_type",
}
PREDICTION_BASE_REQUIRED = [
    "CD_MUNICIPIO_BENEFICIARIO",
    "SG_UF_BENEFICIARIO",
    "QT_BENEFICIARIO_ATIVO",
    "category",
    "age_bucket",
    "SEXO",
    "claim_count",
    "rate_per_1000",
    "predicted_rate_per_1000",
    "evidence_type",
    "prediction_origin",
    "model_version",
    "training_support_n",
    "training_support_exposure",
    "fallback_level",
    "out_of_support_flag",
    "split",
]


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


def read_prediction_base(path=PREDICTION_BASE_REL):
    """Read the D4 prediction base into the loader frame shape `rows_from_frame` expects.

    The base already carries `scoring.py`'s per-row predictions and origins, so this only renames
    its public columns; nothing is recomputed. The name column is public geography, and the
    PARTNER_CONFIDENTIAL guard still runs on the columns as read.
    """
    import pandas as pd

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"prediction base missing: {path}. Run `pixi run build-prediction-base` first."
        )
    assert_public_path(path)
    frame = pd.read_csv(path)
    assert_public_columns(frame.columns)
    frame = frame.rename(columns=PREDICTION_BASE_RENAME)
    missing = [column for column in PREDICTION_BASE_REQUIRED if column not in frame.columns]
    if missing:
        raise KeyError(f"{path} is missing column(s): {', '.join(missing)}")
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


def read_exposure_mix(exposure_path=DEFAULT_EXPOSURE):
    """Read the public beneficiary census and bucket its ages onto the V2 age buckets.

    The census reports 13 raw ``FAIXA_ETARIA`` values and the V2 table reports the six
    ``AGE_BUCKET_ORDER`` buckets. Post-stratification joins the two, so the mapping is applied
    here. Every census row maps, and every V2 stratum is present in the census, so the join
    loses nothing.
    """
    import pandas as pd

    from app.domain import CENSUS_AGE_BUCKETS

    # Operator and plan codes are identifiers, not numbers. Read them as text so a code like
    # "0001" survives as "0001" rather than becoming 1 and no longer matching the mix.
    frame = pd.read_csv(
        exposure_path,
        dtype={
            "CD_MUNICIPIO": str,
            "CD_OPERADORA": str,
            "CD_PLANO": str,
            "MODALIDADE_OPERADORA": str,
            "SEXO": str,
            "FAIXA_ETARIA": str,
        },
    )
    missing_columns = [c for c in CENSUS_COLUMNS if c not in frame.columns]
    if missing_columns:
        raise KeyError(f"{exposure_path} is missing column(s): {', '.join(missing_columns)}")
    from app.confidentiality import assert_public_columns

    assert_public_columns(frame.columns)

    frame = frame[CENSUS_COLUMNS].copy()
    frame["age_bucket"] = frame["FAIXA_ETARIA"].map(CENSUS_AGE_BUCKETS)
    unmapped = frame["age_bucket"].isna().sum()
    if unmapped:
        raise KeyError(f"{unmapped} census row(s) have an unmapped FAIXA_ETARIA value")
    frame["sg_uf"] = (
        pd.read_csv(exposure_path, usecols=["CD_MUNICIPIO", "SG_UF"], dtype={"CD_MUNICIPIO": str})
        .dropna()
        .drop_duplicates("CD_MUNICIPIO")
        .set_index("CD_MUNICIPIO")["SG_UF"]
        .reindex(frame["CD_MUNICIPIO"])
        .to_numpy()
    )
    return frame


def mix_rows_from_frame(exposure_frame) -> list[dict]:
    """Collapse the census to one row per (municipality, sex, age bucket, operator, plan).

    The census repeats a plan once per mobile record, so counts are summed first. ``share`` is
    the plan's fraction of its own stratum's members and is stored so the request path never
    needs a window function. The census is public parashares data: no partner-confidential
    field reaches this table.
    """
    from app.domain import SEXES

    frame = exposure_frame
    frame = frame[frame["SEXO"].isin(SEXES)]
    frame = frame[frame["CD_MUNICIPIO"].notna()].copy()
    frame["sexo"] = frame["SEXO"]
    frame["cd_operadora"] = frame["CD_OPERADORA"]
    frame["cd_plano"] = frame["CD_PLANO"]
    frame["modalidade"] = frame["MODALIDADE_OPERADORA"]
    frame["membros"] = frame["QT_BENEFICIARIO_ATIVO"]
    grouped = (
        frame.groupby(
            ["CD_MUNICIPIO", "sexo", "age_bucket", "cd_operadora", "cd_plano", "modalidade"],
            dropna=False,
        )["membros"]
        .sum()
        .reset_index()
    )
    stratum_total = grouped.groupby(["CD_MUNICIPIO", "sexo", "age_bucket"])[
        "membros"
    ].transform("sum")
    uf_lookup = dict(
        zip(exposure_frame["CD_MUNICIPIO"], exposure_frame["sg_uf"])
    )

    rows = []
    for index, record in enumerate(grouped.itertuples(index=False)):
        total = float(stratum_total.iloc[index])
        if not total:
            continue
        rows.append(
            {
                "cd_municipio": str(record.CD_MUNICIPIO),
                "sg_uf": str(uf_lookup.get(record.CD_MUNICIPIO) or ""),
                "sexo": str(record.sexo),
                "age_bucket": str(record.age_bucket),
                "cd_operadora": str(record.cd_operadora),
                "cd_plano": str(record.cd_plano),
                "modalidade": None if record.modalidade is None else str(record.modalidade),
                "beneficiarios": int(record.membros),
                "share": float(record.membros) / total,
            }
        )
    return rows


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
    mix_rows=None,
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

    # The mix is replaced wholesale, like the modelled cells, so a re-run cannot leave a stale
    # plan behind. Leaving it empty is meaningful: /plans then reports BLOCK for the period
    # rather than serving a basket with no census behind it.
    session.execute(delete(PlanMix).where(PlanMix.period_id == period.id))
    for row in mix_rows or []:
        session.add(PlanMix(period_id=period.id, **row))
    session.commit()
    return len(rows)


def main() -> None:
    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())
    frame = score_operational(read_frame())
    rows = rows_from_frame(frame)
    mix_rows = []
    if Path(DEFAULT_EXPOSURE).exists():
        mix_rows = mix_rows_from_frame(read_exposure_mix())
    session = get_session_factory()()
    try:
        loaded = load_into(session, rows, mix_rows=mix_rows)
    finally:
        session.close()
    print(f"loaded {loaded} rows and {len(mix_rows)} plan_mix rows into the dashboard store")


if __name__ == "__main__":
    main()
