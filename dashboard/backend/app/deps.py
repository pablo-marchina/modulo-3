import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from .auth import read_session_token
from .config import get_settings
from .db import get_db
from .gates import GateStatus, require_open_gate
from .models import User

DbSession = Annotated[Session, Depends(get_db)]


def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
    expected = get_settings().dashboard_api_key
    if not expected:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "DASHBOARD_API_KEY is not configured",
        )
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing X-API-Key")


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def _current_user_or_none(request: Request, db: Session) -> User | None:
    settings = get_settings()
    token = request.cookies.get(settings.auth_cookie_name) or _bearer_token(request)
    if not token:
        return None
    decoded = read_session_token(settings.auth_session_secret, token)
    if decoded is None:
        return None
    user_id, session_version = decoded
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    # A token minted before the last logout or password change carries a stale version.
    if session_version != user.session_version:
        return None
    return user


def get_current_user(request: Request, db: DbSession) -> User:
    """The active user behind the signed session cookie (or a Bearer token), else 401.

    The cookie is set by ``POST /auth/login`` and travels same-origin through the frontend's
    ``/api`` rewrite; the Bearer form is there for scripts and tests.
    """
    user = _current_user_or_none(request, db)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_user(user: CurrentUser) -> User:
    """Any authenticated, active account."""
    return user


def require_admin(user: CurrentUser) -> User:
    """Only an ``admin`` account; a ``viewer`` gets 403."""
    if user.role != User.ROLE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin role required")
    return user


def require_upload_authorized(
    request: Request,
    db: DbSession,
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    """Authorize ``POST /datasets`` by the shared ``X-API-Key`` (scripts) or an admin session (UI).

    Scripts keep the key so unattended uploads do not need a login; the dashboard sends the admin's
    session cookie instead.
    """
    expected = get_settings().dashboard_api_key
    if expected and x_api_key and secrets.compare_digest(x_api_key, expected):
        return
    user = _current_user_or_none(request, db)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.role != User.ROLE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin role required")


def require_gate() -> GateStatus:
    """The release gate, for the modelled layers that have no data-quality dimension.

    ``/plans`` does not use this. It reports ``BLOCK`` inside its own envelope rather than
    raising, so a client renders the layer's state and reason from a single response.
    """
    return require_open_gate()
