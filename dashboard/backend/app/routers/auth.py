"""Login, logout and the current user.

``POST /auth/login`` verifies the password and sets the signed session cookie;
``POST /auth/logout`` clears it; ``GET /auth/me`` lets the frontend bootstrap the session. Accounts
are created out of band (``dashboard-create-user`` or the bootstrap admin), never here.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import func, select

from ..auth import create_session_token, hash_password, read_session_token, verify_password
from ..config import get_settings
from ..deps import CurrentUser, DbSession
from ..models import User
from ..schemas import LoginIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

# Login throttle: after this many consecutive failures the account is locked for the window below.
# Kept in the database (not in memory) because a serverless deployment has no shared process state.
MAX_FAILED_LOGINS = 10
LOCKOUT_SECONDS = 15 * 60

# A fixed hash used only to spend the same scrypt time on a missing or inactive account, so the
# response time does not reveal whether an email exists.
_DUMMY_HASH = hash_password("timing-equalizer-not-a-real-password")

_INVALID_CREDENTIALS = "invalid email or password"


def user_out(user: User) -> UserOut:
    return UserOut(email=user.email, name=user.name or user.email, role=user.role)


def _as_aware(value: datetime | None) -> datetime | None:
    """SQLite drops the timezone; treat a naive stored lock as UTC."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, response: Response, db: DbSession) -> UserOut:
    settings = get_settings()
    email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == email)
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    # One message for a wrong email, an inactive account and a wrong password, so the response does
    # not reveal which accounts exist; every refusal runs scrypt, so their timing matches too.
    if user is None or not user.is_active:
        verify_password(payload.password, _DUMMY_HASH)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID_CREDENTIALS)
    locked_until = _as_aware(user.locked_until)
    if locked_until is not None and locked_until > now:
        verify_password(payload.password, _DUMMY_HASH)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID_CREDENTIALS)
    if not verify_password(payload.password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(seconds=LOCKOUT_SECONDS)
            user.failed_login_count = 0
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _INVALID_CREDENTIALS)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    db.commit()
    token = create_session_token(
        settings.auth_session_secret,
        user.id,
        settings.auth_session_ttl_seconds,
        session_version=user.session_version,
    )
    response.set_cookie(
        settings.auth_cookie_name,
        token,
        max_age=settings.auth_session_ttl_seconds,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return user_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    """Clear the cookie and revoke the token behind it.

    Deleting the cookie only stops a browser from sending it; a token already captured stays valid
    until it expires. Bumping ``session_version`` makes every token minted before now fail the
    version check in ``app.deps``, so logout genuinely revokes it. A missing or invalid session is
    still a 204: logout is idempotent.
    """
    settings = get_settings()
    token = request.cookies.get(settings.auth_cookie_name)
    if token:
        decoded = read_session_token(settings.auth_session_secret, token)
        if decoded is not None:
            user = db.get(User, decoded[0])
            if user is not None:
                user.session_version += 1
                db.commit()
    response.delete_cookie(settings.auth_cookie_name, path="/")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)
