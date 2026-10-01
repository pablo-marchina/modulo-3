from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select

import load_neon
from app import domain
from app.models import Period, PlanMix, Potential
from load_neon import (
    load_into,
    mix_rows_from_frame,
    read_exposure_mix,
    read_frame,
    rows_from_frame,
    score_operational,
)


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


def _census_row(municipality="800001", operador="0001", plano="0001-01", faixa="40 a 49 anos",
                sexo="Feminino", membros=1, uf="PA", modalidade="AMBULATORIAL"):
    return {
        "ID_CMPT_MOVEL": f"{municipality}-{operador}-{plano}-{membros}",
        "SG_UF": uf,
        "CD_MUNICIPIO": municipality,
        "CD_OPERADORA": operador,
        "MODALIDADE_OPERADORA": modalidade,
        "CD_PLANO": plano,
        "NM_MUNICIPIO": f"Cidade {municipality}",
        "SEXO": sexo,
        "FAIXA_ETARIA": faixa,
        "QT_BENEFICIARIO_ATIVO": membros,
    }


def _write_census(path, rows):
    import pandas as pd

    pd.DataFrame(rows).to_csv(path, index=False)


def test_read_exposure_mix_maps_every_age_band(tmp_path):
    pytest.importorskip("pandas")
    from app.domain import CENSUS_AGE_BUCKETS

    path = tmp_path / "census.csv"
    _write_census(path, [_census_row(faixa=faixa) for faixa in CENSUS_AGE_BUCKETS])
    frame = read_exposure_mix(path)
    assert len(frame) == len(CENSUS_AGE_BUCKETS)
    assert set(frame["age_bucket"]) <= set(domain.AGE_BUCKET_ORDER)
    assert frame["age_bucket"].notna().all()


def test_read_exposure_mix_rejects_missing_column(tmp_path):
    pytest.importorskip("pandas")
    path = tmp_path / "census.csv"
    row = _census_row()
    row.pop("CD_PLANO")
    _write_census(path, [row])
    with pytest.raises(KeyError, match="CD_PLANO"):
        read_exposure_mix(path)


def test_read_exposure_mix_rejects_unmapped_age_band(tmp_path):
    pytest.importorskip("pandas")
    path = tmp_path / "census.csv"
    _write_census(path, [_census_row(faixa="100 anos ou mais")])
    with pytest.raises(KeyError, match="unmapped"):
        read_exposure_mix(path)


def test_read_exposure_mix_refuses_partner_columns(tmp_path):
    pytest.importorskip("pandas")
    from app.confidentiality import PartnerConfidentialError

    path = tmp_path / "census.csv"
    row = _census_row()
    row["MARKET_SHARE_PCT"] = 12.0
    _write_census(path, [row])
    with pytest.raises(PartnerConfidentialError):
        read_exposure_mix(path)


def test_mix_rows_shares_sum_to_one_per_stratum():
    pytest.importorskip("pandas")
    frame = _census_frame(
        [
            _census_row(plano="0001-01", membros=30),
            _census_row(plano="0001-02", membros=10),
            _census_row(plano="0002-01", membros=60),
        ]
    )
    rows = mix_rows_from_frame(frame)
    assert len(rows) == 3
    by_plan = {row["cd_plano"]: row for row in rows}
    assert abs(sum(row["share"] for row in rows) - 1.0) < 1e-9
    assert abs(by_plan["0001-01"]["share"] - 0.3) < 1e-9
    assert by_plan["0001-01"]["beneficiarios"] == 30
    assert by_plan["0001-02"]["beneficiarios"] == 10


def test_mix_rows_sum_repeated_mobile_records():
    """A plan appears once per mobile record, so counts must be summed before sharing."""
    pytest.importorskip("pandas")
    frame = _census_frame(
        [
            _census_row(plano="0001-01", membros=5),
            _census_row(plano="0001-01", membros=7),
        ]
    )
    rows = mix_rows_from_frame(frame)
    assert len(rows) == 1
    assert rows[0]["beneficiarios"] == 12
    assert abs(rows[0]["share"] - 1.0) < 1e-9


def test_mix_rows_are_service_independent():
    """The mix carries no service field, which is what lets the join expand by profile alone."""
    pytest.importorskip("pandas")
    frame = _census_frame([_census_row()])
    row = mix_rows_from_frame(frame)[0]
    assert "category" not in row
    assert "predicted_rate_per_1000" not in row


def test_load_into_writes_plan_mix(session_factory):
    session = session_factory()
    try:
        pytest.importorskip("pandas")
        frame = _census_frame([_census_row(membros=40), _census_row(plano="0001-02")])
        mix_rows = mix_rows_from_frame(frame)
        load_into(session, _rows(2), mix_rows=mix_rows)
        stored = session.execute(select(PlanMix)).scalars().all()
        assert len(stored) == len(mix_rows)
        assert {row.cd_operadora for row in stored} == {"0001"}
        assert abs(sum(row.share for row in stored) - 1.0) < 1e-9
    finally:
        session.close()


def test_load_into_replaces_plan_mix_on_rerun(session_factory):
    session = session_factory()
    try:
        pytest.importorskip("pandas")
        first = mix_rows_from_frame(
            _census_frame([_census_row(membros=40), _census_row(plano="0001-02")])
        )
        second = mix_rows_from_frame(_census_frame([_census_row(membros=9)]))
        load_into(session, _rows(1), mix_rows=first)
        load_into(session, _rows(1), mix_rows=second)
        stored = session.execute(select(PlanMix)).scalars().all()
        assert len(stored) == len(second)
    finally:
        session.close()


def test_load_into_without_mix_leaves_no_plan_mix(session_factory):
    """A period loaded without census data must end up with no mix, so /plans blocks it."""
    session = session_factory()
    try:
        load_into(session, _rows(1))
        assert session.execute(select(func.count(PlanMix.id))).scalar_one() == 0
    finally:
        session.close()


def test_real_census_matches_v2_grain():
    """The shipped 202507 census must cover every V2 stratum, or post-stratification drops data."""
    pd = pytest.importorskip("pandas")
    exposure = Path(load_neon.DEFAULT_EXPOSURE)
    table = Path(load_neon.DEFAULT_TABLE)
    if not exposure.exists() or not table.exists():
        pytest.skip("202507 interim inputs are not present")

    mix = pd.read_csv(exposure, dtype={"CD_MUNICIPIO": str})
    mix["age_bucket"] = mix["FAIXA_ETARIA"].map(domain.CENSUS_AGE_BUCKETS)
    census_strata = set(
        map(tuple, mix[["CD_MUNICIPIO", "SEXO", "age_bucket"]].drop_duplicates().values)
    )
    modelled = pd.read_csv(table, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
    modelled_strata = set(
        map(
            tuple,
            modelled[["CD_MUNICIPIO_BENEFICIARIO", "SEXO", "age_bucket"]]
            .drop_duplicates()
            .rename(columns={"CD_MUNICIPIO_BENEFICIARIO": "CD_MUNICIPIO"})
            .values,
        )
    )
    assert modelled_strata <= census_strata

    support = mix.groupby(["CD_MUNICIPIO", "SEXO", "age_bucket"])["QT_BENEFICIARIO_ATIVO"].sum()
    exposure_per_stratum = modelled.groupby(
        ["CD_MUNICIPIO_BENEFICIARIO", "SEXO", "age_bucket"]
    )["QT_BENEFICIARIO_ATIVO"].sum()
    ratio = (exposure_per_stratum / support.reindex(exposure_per_stratum.index)).dropna()
    # The census is a uniform 1/5 subsample, which is what makes the shares proportionally exact.
    assert (ratio.round(3) == 5.0).all()


def _census_frame(rows):
    """Write a census to a temp file and read it back the way the loader does."""
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "census.csv"
        _write_census(path, rows)
        return read_exposure_mix(path)
