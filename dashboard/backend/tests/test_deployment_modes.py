"""The deployed (public) app must refuse uploads and hide the interactive docs.

`POST /datasets` scores the uploaded month with the full scoring stack, which the public
deployment does not ship, so the deployed app answers 503 there. These tests pin that rule and
the serverless engine choice that goes with it.
"""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.pool import NullPool

from app.config import DEV_SESSION_FALLBACK, Settings
from app.db import build_engine
from app.main import create_app

PRODUCTION = {
    "environment": "production",
    "database_url": "postgresql://user:pass@host/db?sslmode=require",
    "dashboard_api_key": "secret",
    "dashboard_mode": "public",
    "allowed_origins": "https://frontend.example",
    "auth_session_secret": "a-real-production-session-secret",
}


def test_public_deployment_refuses_uploads():
    app = create_app(Settings(**PRODUCTION))
    with TestClient(app) as client:
        response = client.post("/datasets")
    assert response.status_code == 503
    assert "disabled" in response.json()["detail"]
    assert "scoring" in response.json()["reason"]


def test_public_deployment_hides_docs_and_openapi():
    app = create_app(Settings(**PRODUCTION))
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_health_reports_mode_and_uploads():
    app = create_app(Settings(**PRODUCTION))
    with TestClient(app) as client:
        body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["environment"] == "production"
    assert body["mode"] == "public"
    assert body["uploads"] is False


def test_local_environment_serves_uploads():
    app = create_app(Settings(environment="local", dashboard_mode="local"))
    with TestClient(app) as client:
        response = client.post("/datasets")
    # The real router is mounted (a missing file is a 422), not the 503 fallback.
    assert response.status_code != 503


def test_uploads_can_be_forced_off_by_configuration():
    app = create_app(Settings(environment="local", dashboard_mode="local", enable_uploads=False))
    with TestClient(app) as client:
        assert client.post("/datasets").status_code == 503


def test_a_non_sqlite_database_refuses_the_development_session_key():
    # Even with ENVIRONMENT left at local, a real (non-SQLite) database must not keep the
    # repository-visible fallback key, or a missing variable would open the server.
    with pytest.raises(ValidationError):
        Settings(
            environment="local",
            database_url="postgresql://user:pass@host/db?sslmode=require",
            auth_session_secret=DEV_SESSION_FALLBACK,
        )
    # A local SQLite database keeps the fallback, so the suite and a laptop run need no secret.
    assert Settings(database_url="sqlite://").auth_session_secret == DEV_SESSION_FALLBACK


def test_build_engine_uses_nullpool_for_postgres():
    engine = build_engine(Settings(**PRODUCTION))
    assert isinstance(engine.pool, NullPool)


def test_build_engine_keeps_a_pool_for_sqlite():
    engine = build_engine(Settings(database_url="sqlite:///:memory:"))
    assert not isinstance(engine.pool, NullPool)
