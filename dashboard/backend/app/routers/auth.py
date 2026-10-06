"""Login, logout and the current user.

``POST /auth/login`` verifies the password and sets the signed session cookie;
``POST /auth/logout`` clears it; ``GET /auth/me`` lets the frontend bootstrap the session. Accounts
are created out of band (``dashboard-create-user`` or the bootstrap admin), never here.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from ..auth import create_session_token, verify_password
from ..config import get_settings
from ..deps import CurrentUser, DbSession
from ..models import User
from ..schemas import LoginIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(user: User) -> UserOut:
    return UserOut(email=user.email, name=user.name or user.email, role=user.role)


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, response: Response, db: DbSession) -> UserOut:
    settings = get_settings()
    email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == email)
    ).scalar_one_or_none()
    # One message for a wrong email and a wrong password, so the response does not reveal which
    # accounts exist.
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid email or password")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    token = create_session_token(
        settings.auth_session_secret, user.id, settings.auth_session_ttl_seconds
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
def logout(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(settings.auth_cookie_name, path="/")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return user_out(user)
