from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import Period, Potential
from load_neon import load_into, read_frame, rows_from_frame, score_operational


def _row(index: int) -> dict:
    exposure = 100 + index
    claim_count = index % 3
    predicted = 1.5
    return {
        "cd_municipio": f"80{index:04d}",
        "sg_uf": "PA",
        "nm_municipio": f"Cidade {index}",
        "category": "breast_imaging",
        "age_bucket": "40-49",
        "sexo": "Feminino",
        "exposure": exposure,
        "claim_count": claim_count,
        "observed_rate_per_1000": claim_count / exposure * 1000,
        "predicted_rate_per_1000": predicted,
        "predicted_expected_events": predicted / 1000 * exposure,
        "observed_evidence_type": "OBSERVED",
        "predicted_evidence_type": "MODEL_PREDICTED",
        "prediction_origin": "OOF_DEVELOPMENT",
        "model_version": "202507",
        "split": "development",
    }


def _rows(count: int) -> list[dict]:
    return [_row(index) for index in range(count)]


def _count(session) -> int:
    return session.execute(select(func.count(Potential.id))).scalar_one()


def test_load_into_is_idempotent(session_factory):
    session = session_factory()
    try:
        assert load_into(session, _rows(5)) == 5
        assert _count(session) == 5
        load_into(session, _rows(5))
        assert _count(session) == 5
    finally:
        session.close()


def test_load_into_marks_period_as_ans(session_factory):
    session = session_factory()
    try:
        load_into(session, _rows(2), period_code="202508", reference_month=date(2025, 8, 1))
        period = session.execute(
            select(Period).where(Period.period_code == "202508")
        ).scalar_one()
        assert period.source == "ans"
        assert period.reference_month == date(2025, 8, 1)
    finally:
        session.close()


def test_load_into_sets_model_evidence_and_origin(session_factory):
    session = session_factory()
    try:
        load_into(session, _rows(3))
        rows = session.execute(select(Potential)).scalars().all()
        assert {row.split for row in rows} == {"development"}
        assert {row.model_id for row in rows} == {"stratified_rate_benchmark"}
        assert {row.observed_evidence_type for row in rows} == {"OBSERVED"}
        assert {row.predicted_evidence_type for row in rows} == {"MODEL_PREDICTED"}
        assert {row.prediction_origin for row in rows} == {"OOF_DEVELOPMENT"}
    finally:
        session.close()


def test_load_into_keeps_sealed_origin(session_factory):
    session = session_factory()
    try:
        sealed = _row(9)
        sealed["split"] = "sealed_holdout"
        sealed["prediction_origin"] = "SEALED_HOLDOUT"
        load_into(session, [sealed])
        row = session.execute(select(Potential)).scalar_one()
        assert row.prediction_origin == "SEALED_HOLDOUT"
        assert row.split == "sealed_holdout"
    finally:
        session.close()


def _write_table(path, rows):
    import pandas as pd

    pd.DataFrame(rows).to_csv(path, index=False)


def test_read_frame_includes_sealed(tmp_path):
    pytest.importorskip("pandas")
    table = tmp_path / "table.csv"
    base = {
        "SG_UF_BENEFICIARIO": "PA",
        "category": "breast_imaging",
        "age_bucket": "40-49",
        "SEXO": "Feminino",
        "QT_BENEFICIARIO_ATIVO": 100,
        "claim_count": 1,
        "rate_per_link": 0.01,
        "rate_per_1000": 10.0,
    }
    _write_table(
        table,
        [
            {**base, "CD_MUNICIPIO_BENEFICIARIO": "800001", "split": "development"},
            {**base, "CD_MUNICIPIO_BENEFICIARIO": "800002", "split": "sealed_holdout"},
        ],
    )
    frame = read_frame(table, exposure_path=tmp_path / "missing.csv")
    assert set(frame["split"]) == {"development", "sealed_holdout"}
    assert len(frame) == 2
    assert list(frame["nm_municipio"]) == [None, None]


def test_score_operational_matches_the_benchmark():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame(
        [
            {
                "CD_MUNICIPIO_BENEFICIARIO": "800001",
                "SG_UF_BENEFICIARIO": "PA",
                "category": "breast_imaging",
                "age_bucket": "40-49",
                "SEXO": "Feminino",
                "QT_BENEFICIARIO_ATIVO": 100,
                "claim_count": 1,
                "rate_per_1000": 10.0,
                "split": "development",
            },
            {
                "CD_MUNICIPIO_BENEFICIARIO": "800002",
                "SG_UF_BENEFICIARIO": "PA",
                "category": "breast_imaging",
                "age_bucket": "40-49",
                "SEXO": "Feminino",
                "QT_BENEFICIARIO_ATIVO": 300,
                "claim_count": 9,
                "rate_per_1000": 30.0,
                "split": "sealed_holdout",
            },
        ]
    )
    scored = score_operational(frame)
    assert list(scored["predicted_rate_per_1000"]) == pytest.approx([25.0, 25.0])
    assert list(rows_from_frame(scored)[0]) == [
        "cd_municipio",
        "sg_uf",
        "nm_municipio",
        "category",
        "age_bucket",
        "sexo",
        "exposure",
        "claim_count",
        "observed_rate_per_1000",
        "predicted_rate_per_1000",
        "predicted_expected_events",
        "observed_evidence_type",
        "predicted_evidence_type",
        "prediction_origin",
        "model_version",
        "split",
    ]
