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
    body = _dataset_body("202508")
    body["rows"] = [
        {
            "cd_municipio": "955555",
            "sg_uf": "AC",
            "category": "breast_imaging",
            "age_bucket": "40-49",
            "sexo": "Feminino",
            "exposure": 100,
            "claim_count": 0,
            "predicted_rate_per_1000": 10.0,
            "predicted_expected_events": 1.0,
        }
    ]
    assert (
        client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code
        == 201
    )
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


def test_dataset_post_requires_api_key(client):
    payload = {"period_code": "202508", "label": "x", "reference_month": "2025-08-01", "rows": [{}]}
    assert client.post("/datasets", json=payload).status_code == 401
    assert (
        client.post("/datasets", headers={"X-API-Key": "wrong"}, json=payload).status_code
        == 401
    )


def _dataset_body(period_code: str, **row_overrides) -> dict:
    row = {
        "cd_municipio": "900001",
        "sg_uf": "AC",
        "category": "breast_imaging",
        "age_bucket": "40-49",
        "sexo": "Feminino",
        "exposure": 120,
        "claim_count": 3,
    }
    row.update(row_overrides)
    reference_month = f"{period_code[:4]}-{period_code[4:]}-01" if period_code.isdigit() and len(period_code) == 6 else "2025-08-01"
    return {
        "period_code": period_code,
        "label": f"Period {period_code}",
        "reference_month": reference_month,
        "rows": [row],
    }


def test_dataset_post_creates_period_and_makes_it_current(client):
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"}, json=_dataset_body("202508")
    )
    assert response.status_code == 201
    assert response.json() == {"period_code": "202508", "rows_ingested": 1}
    periods = {row["period_code"]: row for row in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202507"]["is_current"] is False


def test_dataset_post_duplicate_period_conflicts(client):
    response = client.post(
        "/datasets", headers={"X-API-Key": "test-key"}, json=_dataset_body("202507")
    )
    assert response.status_code == 409


def test_dataset_post_rejects_duplicate_grain(client):
    body = _dataset_body("202512")
    body["rows"] = [body["rows"][0], dict(body["rows"][0])]
    response = client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body)
    assert response.status_code == 422


def test_dataset_post_rejects_empty_rows(client):
    body = _dataset_body("202512")
    body["rows"] = []
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 422


def test_dataset_post_keeps_newer_month_current(client):
    headers = {"X-API-Key": "test-key"}
    assert client.post("/datasets", headers=headers, json=_dataset_body("202508")).status_code == 201
    assert client.post("/datasets", headers=headers, json=_dataset_body("202506")).status_code == 201
    periods = {row["period_code"]: row for row in client.get("/meta").json()["periods"]}
    assert periods["202508"]["is_current"] is True
    assert periods["202506"]["is_current"] is False


def test_dataset_post_rejects_unknown_domain_values(client):
    headers = {"X-API-Key": "test-key"}
    assert client.post("/datasets", headers=headers, json=_dataset_body("bad")).status_code == 422
    assert (
        client.post("/datasets", headers=headers, json=_dataset_body("202508", age_bucket="banana")).status_code
        == 422
    )
    assert (
        client.post("/datasets", headers=headers, json=_dataset_body("202509", category="nope")).status_code
        == 422
    )
    assert (
        client.post("/datasets", headers=headers, json=_dataset_body("202510", sexo="Outro")).status_code
        == 422
    )
    assert (
        client.post("/datasets", headers=headers, json=_dataset_body("202511", sg_uf="SP")).status_code
        == 422
    )


def test_dataset_post_rejects_inconsistent_predicted_events(client):
    body = _dataset_body("202508", predicted_rate_per_1000=20.0, predicted_expected_events=999.0)
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 422


def test_dataset_post_rejects_unknown_model_id(client):
    body = _dataset_body("202508", model_id="nope")
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 422


def test_dataset_post_rejects_period_reference_mismatch(client):
    body = _dataset_body("202508")
    body["reference_month"] = "2025-09-01"
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 422


def test_dataset_post_rejects_inconsistent_observed_rate(client):
    body = _dataset_body("202508", observed_rate_per_1000=999.0)
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 422


def test_dataset_post_accepts_consistent_observed_rate(client):
    body = _dataset_body("202508", observed_rate_per_1000=25.0)
    assert client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body).status_code == 201


def test_dataset_post_rejects_partner_columns(client):
    response = client.post(
        "/datasets",
        headers={"X-API-Key": "test-key"},
        json=_dataset_body("202509", **{"MARKET_SHARE_PCT": 42.0}),
    )
    assert response.status_code == 422
    assert "MARKET_SHARE_PCT" in str(response.json())


def test_dataset_post_rejects_partner_source(client):
    body = _dataset_body("202510")
    body["source"] = "partner"
    response = client.post("/datasets", headers={"X-API-Key": "test-key"}, json=body)
    assert response.status_code == 422


def test_dataset_post_rejects_sealed_rows(client):
    response = client.post(
        "/datasets",
        headers={"X-API-Key": "test-key"},
        json=_dataset_body("202511", split="sealed_holdout"),
    )
    assert response.status_code == 422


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
    forbidden = (
        "import pandas",
        "from pandas",
        "import sklearn",
        "from sklearn",
        "import numpy",
        "from numpy",
    )
    offenders = [
        str(path.relative_to(app_dir))
        for path in app_dir.rglob("*.py")
        if any(token in path.read_text(encoding="utf-8") for token in forbidden)
    ]
    assert offenders == []
