import csv
import io

import pytest
from sqlalchemy import create_engine, event, select, update
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.ingest import MUNICIPIO as MUNICIPIO_COL
from app.ingest import (
    IngestError,
    fit_model,
    ingest_csv,
    load_training_frame,
    read_frame,
    score_frame,
    validate_frame,
)
from app.models import Period, Potential
from app.seed import seed_database

COLUMNS = [
    "CD_MUNICIPIO_BENEFICIARIO", "SG_UF_BENEFICIARIO", "category", "age_bucket",
    "SEXO", "QT_BENEFICIARIO_ATIVO", "claim_count", "rate_per_1000", "reference_month",
]


def _row(month="202508", municipio="900001", uf="AC", category="breast_imaging",
         age="40-49", sexo="Feminino", exposure=120, claim=3):
    return {
        "CD_MUNICIPIO_BENEFICIARIO": municipio, "SG_UF_BENEFICIARIO": uf,
        "category": category, "age_bucket": age, "SEXO": sexo,
        "QT_BENEFICIARIO_ATIVO": exposure, "claim_count": claim,
        "rate_per_1000": (claim / exposure * 1000) if exposure else 0.0,
        "reference_month": month,
    }


def _csv(rows, columns=None):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns or COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode()


def _scoring_frame(frame):
    return frame.assign(
        **{
            "QT_BENEFICIARIO_ATIVO": frame["QT_BENEFICIARIO_ATIVO"].astype(float),
            "rate_per_1000": frame["rate_per_1000"].astype(float),
        }
    )


def _fresh_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    seed_database(session)
    # the app only fits on non-synthetic FIT_MONTH rows; the fixture stands in for the loaded base
    session.execute(update(Period).where(Period.period_code == "202507").values(source="ans"))
    session.commit()
    return session


def _period_rows(session, period_code):
    period = session.execute(select(Period).where(Period.period_code == period_code)).scalar_one()
    rows = session.execute(
        select(Potential).where(Potential.period_id == period.id).order_by(Potential.cd_municipio)
    ).scalars().all()
    return [
        (row.cd_municipio, row.category, row.age_bucket, row.sexo, row.exposure, row.claim_count,
         round(row.observed_rate_per_1000, 6), round(row.predicted_rate_per_1000, 6),
         round(row.predicted_expected_events, 6), row.observed_evidence_type,
         row.predicted_evidence_type, row.prediction_origin, row.model_version, row.split)
        for row in rows
    ]


TWO_ROWS = [_row(municipio="900001", claim=3), _row(municipio="900002", exposure=300, claim=9)]


def test_http_and_cli_produce_the_same_period(client, session_factory):
    data = _csv(TWO_ROWS)
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", data, "text/csv")}, data={"source": "ans"},
    )
    assert response.status_code == 201, response.text

    http_session = session_factory()
    try:
        http_rows = _period_rows(http_session, "202508")
    finally:
        http_session.close()

    cli_session = _fresh_session()
    try:
        period_code, count = ingest_csv(cli_session, data, source="ans")
        cli_rows = _period_rows(cli_session, period_code)
    finally:
        cli_session.close()

    assert period_code == "202508"
    assert count == len(TWO_ROWS)
    assert http_rows == cli_rows


def test_upload_scores_with_a_model_fit_on_the_fit_month(client, session_factory):
    from final_model.scoring import predict

    data = _csv(TWO_ROWS)
    assert client.post(
        "/datasets", headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", data, "text/csv")}, data={"source": "ans"},
    ).status_code == 201

    session = session_factory()
    try:
        model = fit_model(session, "202507")
        scoring = _scoring_frame(read_frame(data))
        expected = [
            round(float(value), 6)
            for value in predict(scoring, model, prediction_origin="OUT_OF_TIME")[
                "predicted_rate_per_1000"
            ]
        ]
        stored = [row[7] for row in _period_rows(session, "202508")]
    finally:
        session.close()
    assert stored == expected


def test_predictions_do_not_depend_on_the_uploaded_months_own_claims():
    # the model is fit on FIT_MONTH, so the month's own claims cannot drive its predictions:
    # doubling every claim must not change the predicted rate
    base = _csv([_row(municipio="900001", claim=3), _row(municipio="900002", claim=6)])
    doubled = _csv([_row(municipio="900001", claim=6), _row(municipio="900002", claim=12)])

    def stored_predictions(data):
        session = _fresh_session()
        try:
            ingest_csv(session, data)
            return [(row[0], row[7]) for row in _period_rows(session, "202508")]
        finally:
            session.close()

    assert stored_predictions(base) == stored_predictions(doubled)


def test_a_later_month_does_not_learn_from_an_earlier_upload():
    # the model is always fit on FIT_MONTH, so an earlier uploaded month must not become training
    # data for a later one (the review's August-leaks-into-September probe)
    def predictions_after(uploaded_before):
        session = _fresh_session()
        try:
            if uploaded_before is not None:
                ingest_csv(session, _csv(uploaded_before))
            ingest_csv(session, _csv([_row(month="202509", municipio="900001", claim=3)]))
            return [row[7] for row in _period_rows(session, "202509")]
        finally:
            session.close()

    august = [
        _row(month="202508", municipio="900001", claim=999),
        _row(month="202508", municipio="900002", exposure=300, claim=999),
    ]
    assert predictions_after(None) == predictions_after(august)


def test_unseen_stratum_falls_back_to_the_table_mean():
    import pandas as pd

    train = pd.DataFrame(
        [
            {"SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49",
             "SEXO": "Feminino", "QT_BENEFICIARIO_ATIVO": 100.0, "rate_per_1000": 10.0,
             "split": "development"},
            {"SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49",
             "SEXO": "Feminino", "QT_BENEFICIARIO_ATIVO": 300.0, "rate_per_1000": 30.0,
             "split": "development"},
        ]
    )
    from final_model.scoring import fit_rate_table

    model = fit_rate_table(train, model_version="202507", operational=False)
    unseen = pd.DataFrame(
        [{"SG_UF_BENEFICIARIO": "TO", "category": "radiotherapy", "age_bucket": "70+",
          "SEXO": "Masculino", "QT_BENEFICIARIO_ATIVO": 100.0, "claim_count": 0,
          "rate_per_1000": 0.0}]
    )
    scored = score_frame(unseen.copy(), model, "OUT_OF_TIME")
    assert scored["fallback_level"].iloc[0] == "table_mean"
    assert bool(scored["out_of_support_flag"].iloc[0]) is True
    assert scored["predicted_rate_per_1000"].iloc[0] == pytest.approx(model.fallback_rate)


def test_training_frame_excludes_sealed_holdout(session_factory):
    session = session_factory()
    try:
        period = session.execute(
            select(Period).where(Period.period_code == "202507")
        ).scalar_one()
        session.add(
            Potential(
                period_id=period.id, cd_municipio="999999", sg_uf="AC",
                category="breast_imaging", age_bucket="40-49", sexo="Feminino",
                exposure=10, claim_count=1, observed_rate_per_1000=100.0,
                split="sealed_holdout",
            )
        )
        session.commit()
        frame = load_training_frame(session)
    finally:
        session.close()
    assert "sealed_holdout" not in set(frame["split"])


def test_training_frame_skips_synthetic_periods(monkeypatch):
    from app import ingest

    monkeypatch.setattr(ingest, "_read_base_file", lambda: None)
    session = _fresh_session()
    try:
        # flip the fixture base back to synthetic: it must not be used for training
        session.execute(update(Period).where(Period.period_code == "202507").values(source="synthetic"))
        session.commit()
        with pytest.raises(IngestError, match="non-synthetic"):
            load_training_frame(session)
    finally:
        session.close()


def test_default_model_version_matches_the_fit_month():
    from final_model.config import FIT_MONTH

    from app.ingest import DEFAULT_MODEL_VERSION

    assert DEFAULT_MODEL_VERSION == FIT_MONTH


def _expect_error(data: bytes) -> IngestError:
    try:
        validate_frame(read_frame(data))
        raise AssertionError("expected IngestError")
    except IngestError as error:
        return error


@pytest.mark.parametrize("bad_month", ["setembro", "202513", "2025", "abc123", "202500"])
def test_invalid_reference_month_is_rejected_readably(bad_month):
    error = _expect_error(_csv([_row(month=bad_month)]))
    assert "reference_month" in error.errors[0]


def test_leading_zeros_in_the_municipality_are_preserved():
    # the municipality is an identifier, not a measure: 0900001 must not become 900001
    frame, period_code = validate_frame(read_frame(_csv([_row(municipio="0900001")])))
    assert frame[MUNICIPIO_COL].tolist() == ["0900001"]
    assert period_code == "202508"


@pytest.mark.parametrize("bad", ["abc", "", "1", "12ab34"])
def test_invalid_municipality_code_is_rejected(bad):
    joined = "\n".join(_expect_error(_csv([_row(municipio=bad)])).errors)
    assert MUNICIPIO_COL in joined


def test_fractional_or_negative_counts_are_rejected():
    for field, value, rule in (
        ("exposure", "120.5", "whole number"),
        ("claim", 3.5, "whole number"),
        ("exposure", -1, "negative"),
        ("claim", -2, "negative"),
    ):
        row = _row()
        row["QT_BENEFICIARIO_ATIVO" if field == "exposure" else "claim_count"] = value
        if field == "claim" and value == 3.5:
            row["rate_per_1000"] = 29.2682926829
        if field == "claim" and value == -2:
            row["rate_per_1000"] = -20.0
        if field == "exposure" and value == -1:
            row["rate_per_1000"] = 0.0
        joined = "\n".join(_expect_error(_csv([row])).errors)
        assert rule in joined, f"{field}={value} should be rejected as {rule}: {joined}"


def test_a_file_with_only_a_header_is_rejected():
    joined = "\n".join(_expect_error(_csv([])).errors)
    assert "no data rows" in joined


def test_an_unreadable_file_is_rejected():
    joined = "\n".join(_expect_error(b"").errors)
    assert "could not read the CSV" in joined


def _stored_origin(client, month: str) -> str | None:
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", _csv([_row(month=month)]), "text/csv")}, data={},
    )
    assert response.status_code == 201, response.text
    rows = client.get("/potential", params={"period": month}).json()
    return rows[0]["prediction_origin"]


@pytest.mark.parametrize(
    "month,expected",
    [
        ("202508", "OUT_OF_TIME"),
        ("202509", "OUT_OF_TIME"),
        ("202510", "OUT_OF_TIME"),
        ("202511", "OUT_OF_TIME"),
        ("202512", "OUT_OF_TIME"),
        # 202507 is the seeded fixture month, so it is covered by the fixture test instead
        ("202506", "OPERATIONAL"),
        ("202601", "OPERATIONAL"),
        ("202604", "OPERATIONAL"),
    ],
)
def test_origin_defaults_to_out_of_time_inside_the_test_window(client, month, expected):
    assert _stored_origin(client, month) == expected


def test_origin_can_be_overridden(client):
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", _csv([_row(month="202605")]), "text/csv")},
        data={"prediction_origin": "OOF_DEVELOPMENT"},
    )
    assert response.status_code == 201, response.text
    rows = client.get("/potential", params={"period": "202605"}).json()
    assert rows[0]["prediction_origin"] == "OOF_DEVELOPMENT"


def test_unknown_origin_is_rejected(client):
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", _csv([_row(month="202606")]), "text/csv")},
        data={"prediction_origin": "BOGUS"},
    )
    assert response.status_code == 422
    assert "prediction_origin" in response.text


def test_cli_and_http_pick_the_same_default_origin(session_factory):
    # the default is decided inside ingest_csv, so the CLI path cannot land on another origin
    period_code, _ = ingest_csv(session_factory(), _csv([_row(month="202509")]))
    assert period_code == "202509"
    assert _origin_for(session_factory, "202509") == "OUT_OF_TIME"


def _origin_for(session_factory, period_code: str) -> str:
    session = session_factory()
    try:
        period = session.execute(
            select(Period).where(Period.period_code == period_code)
        ).scalar_one()
        row = session.execute(
            select(Potential).where(Potential.period_id == period.id)
        ).scalars().first()
        return row.prediction_origin
    finally:
        session.close()


def test_validation_errors_name_column_and_rule():
    bad = _csv([_row(category="nope"), _row(category="nope")])
    try:
        validate_frame(read_frame(bad))
        raise AssertionError("expected IngestError")
    except IngestError as error:
        joined = "\n".join(error.errors)
        assert "category" in joined
        assert "duplicate" in joined


def test_multiple_months_rejected():
    data = _csv([_row(month="202508"), _row(month="202509", municipio="900002")])
    try:
        validate_frame(read_frame(data))
        raise AssertionError("expected IngestError")
    except IngestError as error:
        assert any("single reference_month" in message for message in error.errors)
