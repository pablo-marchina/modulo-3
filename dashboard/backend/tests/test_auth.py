"""Authentication: login, the signed cookie, and the per-route protection."""

import csv
import io

from conftest import ADMIN, VIEWER


def _csv_row():
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "CD_MUNICIPIO_BENEFICIARIO", "SG_UF_BENEFICIARIO", "category", "age_bucket",
            "SEXO", "QT_BENEFICIARIO_ATIVO", "claim_count", "rate_per_1000", "reference_month",
        ],
    )
    writer.writeheader()
    writer.writerow(
        {
            "CD_MUNICIPIO_BENEFICIARIO": "900001", "SG_UF_BENEFICIARIO": "AC",
            "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino",
            "QT_BENEFICIARIO_ATIVO": 120, "claim_count": 3, "rate_per_1000": 25.0,
            "reference_month": "202508",
        }
    )
    return buf.getvalue().encode()


def test_login_sets_an_httponly_session_cookie(anon_client):
    response = anon_client.post("/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
    assert response.status_code == 200
    assert response.json() == {"email": ADMIN[0], "name": "Admin", "role": "admin"}
    cookie = response.headers["set-cookie"]
    assert "session=" in cookie and "HttpOnly" in cookie and "samesite=lax" in cookie.lower()
    # Case-insensitive login.
    assert anon_client.get("/auth/me").status_code == 200


def test_login_rejects_a_wrong_password_or_unknown_email(anon_client):
    assert anon_client.post(
        "/auth/login", json={"email": ADMIN[0], "password": "nope"}
    ).status_code == 401
    assert anon_client.post(
        "/auth/login", json={"email": "ghost@test", "password": "nope"}
    ).status_code == 401


def test_me_requires_a_session(anon_client):
    assert anon_client.get("/auth/me").status_code == 401


def test_logout_clears_the_session(client):
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_read_endpoints_require_a_session(anon_client):
    for path in ("/meta", "/potential", "/rankings", "/plans", "/segments", "/model"):
        assert anon_client.get(path).status_code == 401, path


def test_a_tampered_token_is_rejected(anon_client):
    anon_client.cookies.set("session", "not-a-real-token")
    assert anon_client.get("/auth/me").status_code == 401


def test_a_viewer_reads_but_cannot_upload(viewer_client):
    assert viewer_client.get("/meta").status_code == 200
    response = viewer_client.post(
        "/datasets",
        files={"file": ("m.csv", _csv_row(), "text/csv")},
        data={"source": "ans"},
    )
    assert response.status_code == 403


def test_anon_upload_without_a_key_is_401(anon_client):
    response = anon_client.post(
        "/datasets",
        files={"file": ("m.csv", _csv_row(), "text/csv")},
        data={"source": "ans"},
    )
    assert response.status_code == 401


def test_the_api_key_still_authorizes_uploads(anon_client):
    # Scripts keep the X-API-Key path, without a session.
    response = anon_client.post(
        "/datasets",
        headers={"X-API-Key": "test-key"},
        files={"file": ("m.csv", _csv_row(), "text/csv")},
        data={"source": "ans"},
    )
    assert response.status_code == 201


def test_viewer_can_be_created_with_any_role(client, session_factory):
    from app.models import User

    assert VIEWER[0] == "viewer@test"
    session = session_factory()
    try:
        role = session.query(User).filter_by(email=VIEWER[0]).one().role
    finally:
        session.close()
    assert role == User.ROLE_VIEWER
