import csv
import io
from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from app import art7, domain, gates
from app.config import Settings
from app.confidentiality import (
    PartnerConfidentialError,
    assert_public_columns,
    assert_public_path,
)
from app.models import Potential
from app.seed import load_fixture, load_model_cards, load_model_cards_bundled

TOTAL_ROWS = len(domain.NORTH_STATES) * 2 * len(domain.SERVICES) * len(domain.AGE_BUCKET_ORDER) * len(domain.SEXES)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_meta_exposes_dimensions(client):
    body = client.get("/meta").json()
    assert set(body["services"]) == set(domain.SERVICES)
    assert body["sexes"] == list(domain.SEXES)
    assert body["age_buckets"] == ["<40", "40-49", "50-59", "60-69", "70+", "Unknown"]
    assert body["ufs"] == list(domain.NORTH_STATES)
    assert body["evidence_types"] == list(domain.EVIDENCE_TYPES)
    assert list(body["prediction_origins"]) == list(domain.PREDICTION_ORIGINS)
    assert "gate" in body and "open" in body["gate"]


def test_potential_returns_fixture_rows(client):
    rows = client.get("/potential").json()
    assert len(rows) == TOTAL_ROWS
    assert rows[0]["period_code"] == "202507"
    assert rows[0]["observed_evidence_type"] == "OBSERVED"
    assert rows[0]["predicted_evidence_type"] == "MODEL_PREDICTED"


def test_potential_reports_total_header(client):
    response = client.get("/potential", params={"uf": "AC"})
    assert int(response.headers["X-Total-Count"]) == len(response.json())


def test_potential_orders_deterministically(client):
    rows = client.get("/potential", params={"municipality": "900001", "limit": 1000}).json()
    keys = [(row["cd_municipio"], row["category"], row["age_bucket"], row["sexo"]) for row in rows]
    assert keys == sorted(keys)


def test_potential_filters(client):
    rows = client.get(
        "/potential",
        params={
            "period": "202507",
            "uf": "AC",
            "municipality": "900001",
            "service": "breast_imaging",
            "age": "40-49",
            "sex": "Feminino",
        },
    ).json()
    assert rows
    assert {row["sg_uf"] for row in rows} == {"AC"}
    assert {row["cd_municipio"] for row in rows} == {"900001"}
    assert {row["category"] for row in rows} == {"breast_imaging"}
    assert {row["age_bucket"] for row in rows} == {"40-49"}
    assert {row["sexo"] for row in rows} == {"Feminino"}


def test_potential_filters_by_observed_evidence_type(client):
    rows = client.get("/potential", params={"observed_evidence_type": "OBSERVED"}).json()
    assert len(rows) == TOTAL_ROWS
    assert {row["observed_evidence_type"] for row in rows} == {"OBSERVED"}


def test_potential_includes_sealed_holdout(client, session_factory):
    session = session_factory()
    try:
        period_id = session.execute(select(Potential.period_id)).scalars().first()
        session.add(
            Potential(
                period_id=period_id,
                cd_municipio="999999",
                sg_uf="AC",
                category="breast_imaging",
                age_bucket="40-49",
                sexo="Feminino",
                exposure=100,
                claim_count=1,
                observed_evidence_type="OBSERVED",
                predicted_evidence_type="MODEL_PREDICTED",
                prediction_origin="SEALED_HOLDOUT",
                split="sealed_holdout",
            )
        )
        session.commit()
    finally:
        session.close()

    response = client.get("/potential", params={"municipality": "999999"})
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["prediction_origin"] == "SEALED_HOLDOUT"
    assert response.headers["X-Total-Count"] == "1"


def test_rankings_city(client):
    rows = client.get("/rankings", params={"level": "city", "top_n": 5}).json()
    assert len(rows) <= 5
    assert [row["rank"] for row in rows] == list(range(1, len(rows) + 1))
    assert all(row["cd_municipio"] for row in rows)
    assert all("expected_events" in row for row in rows)
    assert all(row["measure"] == "service_event_equivalents" for row in rows)


def test_rankings_orders_by_expected_events(client):
    rows = client.get("/rankings", params={"level": "city", "top_n": 5}).json()
    events = [row["expected_events"] for row in rows]
    assert events == sorted(events, reverse=True)


def test_rankings_state(client):
    rows = client.get("/rankings", params={"level": "state"}).json()
    assert {row["sg_uf"] for row in rows} == set(domain.NORTH_STATES)
    assert all(row["cd_municipio"] is None for row in rows)
    assert all(row["nm_municipio"] is None for row in rows)


def test_rankings_uses_current_period_only(client):
    response = _upload(client, _csv_bytes([_csv_row("202508", municipio="955555", claim=0)]))
    assert response.status_code == 201, response.text
    rows = client.get("/rankings", params={"level": "city"}).json()
    assert {row["cd_municipio"] for row in rows} == {"955555"}


def test_rankings_service_filter(client):
    rows = client.get("/rankings", params={"level": "city", "service": "breast_imaging"}).json()
    assert rows
    assert {row["service"] for row in rows} == {"breast_imaging"}
    assert {row["measure"] for row in rows} == {"service_expected_events"}


def test_rankings_counts_exposure_once_across_services(client):
    cross = {
        row["cd_municipio"]: row["exposure"]
        for row in client.get("/rankings", params={"level": "city"}).json()
    }
    single = {
        row["cd_municipio"]: row["exposure"]
        for row in client.get(
            "/rankings", params={"level": "city", "service": "breast_imaging"}
        ).json()
    }
    assert cross == single


def test_rankings_pareto_subset(client):
    everything = client.get("/rankings", params={"level": "city"}).json()
    frontier = client.get("/rankings", params={"level": "city", "pareto": "true"}).json()
    assert 0 < len(frontier) <= len(everything)
    assert all(row["pareto"] for row in frontier)


def test_rankings_rejects_bad_level(client):
    assert client.get("/rankings", params={"level": "galaxy"}).status_code == 400


def test_plans_gated_when_evidence_missing(client, monkeypatch, tmp_path):
    monkeypatch.setattr(art7, "results_dir", lambda: tmp_path)
    monkeypatch.setattr(art7, "BUNDLED_GATE_SNAPSHOT", tmp_path / "missing.json")
    response = client.get("/plans")
    assert response.status_code == 409
    body = response.json()
    assert body["gate"]["open"] is False
    assert body["detail"] == "plans are gated"


def test_gate_falls_back_to_bundled_snapshot(monkeypatch, tmp_path):
    monkeypatch.setattr(art7, "results_dir", lambda: tmp_path)
    status = gates.evaluate_release_gate()
    assert status.open is True
    assert status.reason


def test_plans_served_when_gate_open(client):
    response = client.get("/plans")
    assert response.status_code == 200
    rows = response.json()
    assert rows and rows[0]["rank"] == 1


def test_segments(client):
    rows = client.get("/segments").json()
    assert len(rows) == len(domain.NORTH_STATES) * 2
    assert {row["cluster_label"] for row in rows}


def test_model_cards(client):
    rows = client.get("/model").json()
    assert len(rows) == 6
    recommended = [row for row in rows if row["recommended"]]
    assert [row["model_id"] for row in recommended] == ["stratified_rate_benchmark"]
    assert all(row["selection_metric"] == "exposure_weighted_mae" for row in rows)


def test_model_card_seeded_with_real_metrics():
    cards = {card["model_id"]: card for card in load_model_cards()}
    benchmark = cards["stratified_rate_benchmark"]
    assert benchmark["cv_test_mae"] == pytest.approx(1.1023167089651962)
    assert benchmark["sealed_exposure_weighted_mae"] == pytest.approx(0.8088055162370585)


def test_bundled_model_cards_match_live():
    assert load_model_cards() == load_model_cards_bundled()


def test_production_settings_require_database_and_key():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="sqlite:///dashboard_local.db",
            dashboard_api_key="k",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            database_url="postgresql://user:pass@host/db",
            dashboard_api_key="",
        )
    settings = Settings(
        environment="production",
        database_url="postgresql://user:pass@host/db",
        dashboard_api_key="k",
    )
    assert settings.is_production is True


def _csv_row(reference_month="202508", municipio="900001", sg_uf="AC",
             category="breast_imaging", age="40-49", sexo="Feminino", exposure=120, claim=3):
    rate = (claim / exposure * 1000) if exposure else 0.0
    return {
        "CD_MUNICIPIO_BENEFICIARIO": municipio, "SG_UF_BENEFICIARIO": sg_uf,
        "category": category, "age_bucket": age, "SEXO": sexo,
        "QT_BENEFICIARIO_ATIVO": exposure, "claim_count": claim,
        "rate_per_1000": rate, "reference_month": reference_month,
    }


CSV_COLUMNS = [
    "CD_MUNICIPIO_BENEFICIARIO", "SG_UF_BENEFICIARIO", "category", "age_bucket",
    "SEXO", "QT_BENEFICIARIO_ATIVO", "claim_count", "rate_per_1000", "reference_month",
]


def _csv_bytes(rows, columns=None):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns or CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue().encode()


def _upload(client, data, **form):
    files = {"file": ("month.csv", data, "text/csv")}
    return client.post("/datasets", headers={"X-API-Key": "test-key"}, files=files,
                       data=form or {"source": "ans"})


def test_dataset_post_requires_api_key(client):
    data = _csv_bytes([_csv_row()])
    files = {"file": ("month.csv", data, "text/csv")}
    assert client.post("/datasets", files=files).status_code == 401
    assert client.post("/datasets", headers={"X-API-Key": "wrong"}, files=files).status_code == 401


def test_dataset_upload_creates_period_and_makes_it_current(client):
    response = _upload(client, _csv_bytes([_csv_row("202508")]))
    assert response.status_code == 201, response.text
    assert response.json() == {"period_code": "202508", "rows_ingested": 1}
    periods = {p["period_code"]: p for p in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202507"]["is_current"] is False


def test_dataset_upload_duplicate_period_conflicts(client):
    assert _upload(client, _csv_bytes([_csv_row("202507")])).status_code == 409


def test_dataset_upload_rejects_duplicate_keys(client):
    row = _csv_row("202512")
    assert _upload(client, _csv_bytes([row, dict(row)])).status_code == 422


def test_dataset_upload_rejects_multiple_months(client):
    rows = [_csv_row("202508"), _csv_row("202509", municipio="900002")]
    assert _upload(client, _csv_bytes(rows)).status_code == 422


def test_dataset_upload_rejects_negative_exposure(client):
    assert _upload(client, _csv_bytes([_csv_row("202508", exposure=-5)])).status_code == 422


def test_dataset_upload_rejects_unknown_domain(client):
    for overrides in ({"category": "nope"}, {"age": "banana"}, {"sexo": "Outro"}, {"sg_uf": "SP"}):
        assert _upload(client, _csv_bytes([_csv_row("202508", **overrides)])).status_code == 422


def test_dataset_upload_rejects_missing_column(client):
    row = _csv_row("202508")
    row.pop("claim_count")
    columns = [c for c in CSV_COLUMNS if c != "claim_count"]
    response = _upload(client, _csv_bytes([row], columns=columns))
    assert response.status_code == 422
    assert "claim_count" in response.text


def test_dataset_upload_rejects_partner_columns(client):
    row = _csv_row("202509")
    row["MARKET_SHARE_PCT"] = 42.0
    response = _upload(client, _csv_bytes([row], columns=CSV_COLUMNS + ["MARKET_SHARE_PCT"]))
    assert response.status_code == 422
    assert "MARKET_SHARE_PCT" in response.text


def test_dataset_upload_rejects_sealed_rows(client):
    row = _csv_row("202511")
    row["split"] = "sealed_holdout"
    response = _upload(client, _csv_bytes([row], columns=CSV_COLUMNS + ["split"]))
    assert response.status_code == 422


def test_dataset_upload_keeps_newer_month_current(client):
    assert _upload(client, _csv_bytes([_csv_row("202508")])).status_code == 201
    assert _upload(client, _csv_bytes([_csv_row("202506", municipio="900002")])).status_code == 201
    periods = {p["period_code"]: p for p in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202506"]["is_current"] is False


def test_confidentiality_guard():
    with pytest.raises(PartnerConfidentialError):
        assert_public_columns(["cd_municipio", "MARKET_SHARE_PCT"])
    with pytest.raises(PartnerConfidentialError):
        assert_public_path("data/raw/partner/extracted/market_share.csv")
    assert_public_columns(["cd_municipio", "sg_uf"])
    assert_public_path("data/interim/modeling_dataset_v2_202507.csv")


def test_fixture_is_marked_synthetic():
    fixture = load_fixture()
    assert fixture["synthetic"] is True


def test_potential_reflects_loaded_rows(client, session_factory):
    from pathlib import Path

    from load_neon import load_into

    rows = [
        {
            "cd_municipio": "700001",
            "sg_uf": "RO",
            "nm_municipio": "Cidade X",
            "category": "breast_imaging",
            "age_bucket": "40-49",
            "sexo": "Feminino",
            "exposure": 123,
            "claim_count": 4,
            "observed_rate_per_1000": 32.5,
            "predicted_rate_per_1000": 30.0,
            "predicted_expected_events": 3.69,
            "observed_evidence_type": "OBSERVED",
            "predicted_evidence_type": "MODEL_PREDICTED",
            "prediction_origin": "OOF_DEVELOPMENT",
            "model_version": "202507",
            "split": "development",
        }
    ]
    session = session_factory()
    try:
        load_into(session, rows)
    finally:
        session.close()

    got = client.get("/potential", params={"uf": "RO"}).json()
    assert len(got) == 1
    assert got[0]["cd_municipio"] == "700001"
    assert got[0]["claim_count"] == 4


def test_rankings_reflects_loaded_rows(client, session_factory):
    """The same rows the loader writes are what /rankings serves, ranked by expected events."""
    from load_neon import load_into

    def loaded_row(municipality, exposure, predicted_rate):
        return {
            "cd_municipio": municipality,
            "sg_uf": "RO",
            "nm_municipio": f"Cidade {municipality}",
            "category": "breast_imaging",
            "age_bucket": "40-49",
            "sexo": "Feminino",
            "exposure": exposure,
            "claim_count": 3,
            "observed_rate_per_1000": 3.0,
            "predicted_rate_per_1000": predicted_rate,
            "predicted_expected_events": predicted_rate / 1000 * exposure,
            "observed_evidence_type": "OBSERVED",
            "predicted_evidence_type": "MODEL_PREDICTED",
            "prediction_origin": "OOF_DEVELOPMENT",
            "model_version": "202507",
            "training_support_n": 10,
            "training_support_exposure": float(exposure),
            "fallback_level": "stratum",
            "out_of_support_flag": False,
            "split": "development",
        }

    rows = [
        loaded_row("700001", exposure=1000, predicted_rate=5.0),
        loaded_row("700002", exposure=2000, predicted_rate=9.0),
    ]
    session = session_factory()
    try:
        load_into(session, rows, period_code="202508", reference_month=date(2025, 8, 1))
    finally:
        session.close()

    rankings = client.get("/rankings", params={"level": "city"}).json()
    assert {row["cd_municipio"] for row in rankings} == {"700001", "700002"}
    assert [row["cd_municipio"] for row in rankings] == ["700002", "700001"]
    assert all(row["measure"] == "service_event_equivalents" for row in rankings)
    assert rankings[0]["expected_events"] > rankings[1]["expected_events"]


def test_request_path_does_not_import_heavy_libraries():
    from pathlib import Path

    app_dir = Path(__file__).resolve().parents[1] / "app"
    prefixes = ("import pandas", "from pandas", "import sklearn", "from sklearn",
                "import numpy", "from numpy")
    offenders = []
    for path in app_dir.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(prefixes):
                offenders.append(str(path.relative_to(app_dir)))
                break
    assert offenders == []
