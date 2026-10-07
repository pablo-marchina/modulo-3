"""Cross-endpoint contract tests (#228): CORS behavior and the PARTNER_CONFIDENTIAL boundary.

`test_api.py` covers each route and each gate state one by one; this file pins the rules that hold
across every route: the CORS allow-list, and that no partner-confidential field is reachable through
any served response. Data-free: the synthetic fixture is seeded by `conftest`, so CI runs the same
command a developer runs.
"""

from app.main import create_app

ALLOWED_ORIGIN = "http://localhost:3000"
DISALLOWED_ORIGIN = "https://not-allowed.example"

FORBIDDEN_TOKENS = (
    "MARKET_SHARE_PCT",
    "MARKET_SHARE_PCT_INT",
    "CD_CNES",
    "NM_ESTABELECIMENTO_SAUDE",
)

# Every served GET route and the params it needs. A new route must be added here, so the contract
# test fails rather than silently letting an untested endpoint through.
GET_ROUTES = [
    ("/health", {}),
    ("/auth/me", {}),
    ("/meta", {}),
    ("/potential", {}),
    ("/rankings", {"level": "city"}),
    ("/segments", {}),
    ("/model", {}),
    ("/plans", {}),
    ("/plans/filters", {}),
]

def _api_get_paths() -> set[str]:
    """Every GET path the app serves, read off the OpenAPI schema.

    `app.routes` wraps included routers in an opaque object on this FastAPI version, so the schema
    is the reliable inventory.
    """
    schema = create_app().openapi()
    return {path for path, operations in schema["paths"].items() if "get" in operations}


def test_contract_covers_every_get_route():
    assert _api_get_paths() == {path for path, _ in GET_ROUTES}


def test_cors_allows_the_configured_origin(client):
    response = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == ALLOWED_ORIGIN


def test_cors_does_not_echo_an_unconfigured_origin(client):
    response = client.get("/health", headers={"Origin": DISALLOWED_ORIGIN})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") != DISALLOWED_ORIGIN
    assert "access-control-allow-origin" not in response.headers


def test_cors_preflight_allows_get_and_post(client):
    response = client.options(
        "/plans",
        headers={"Origin": ALLOWED_ORIGIN, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code in (200, 204)
    methods = response.headers.get("access-control-allow-methods", "")
    assert "GET" in methods and "POST" in methods


def test_no_route_serves_a_partner_confidential_field(client):
    for path, params in GET_ROUTES:
        response = client.get(path, params=params)
        assert response.status_code == 200, f"{path} -> {response.status_code}: {response.text[:200]}"
        for token in FORBIDDEN_TOKENS:
            assert token not in response.text, f"{token!r} reached the response of {path}"
