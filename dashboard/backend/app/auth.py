"""Password hashing and the signed session cookie.

The whole auth surface uses the standard library only, so the Vercel bundle needs no new
dependency: ``hashlib.scrypt`` for passwords and an HMAC-SHA256 signed, base64url-encoded token for
the session. The FastAPI dependencies that read the cookie live in :mod:`app.deps`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

# scrypt parameters. n=2**14 with r=8 uses ~16 MiB per hash, which is fine per login and too slow
# to brute force in bulk; the values are stored in the hash so they can change later.
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SALT_BYTES = 16
_HASH_PREFIX = "scrypt"


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    """A salted scrypt hash, in a self-describing ``scrypt$n$r$p$salt$hash`` string."""
    salt = os.urandom(_SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=_SCRYPT_DKLEN
    )
    return f"{_HASH_PREFIX}${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64e(salt)}${_b64e(derived)}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check of ``password`` against a stored hash; any malformed hash is a no."""
    try:
        prefix, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if prefix != _HASH_PREFIX:
            return False
        salt = _b64d(salt_b64)
        expected = _b64d(hash_b64)
        derived = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(derived, expected)


def create_session_token(
    secret: str, user_id: int, ttl_seconds: int, *, session_version: int = 0, now: float | None = None
) -> str:
    """Sign ``{user_id, version, expiry}`` into ``payload.signature`` (base64url, no padding).

    ``session_version`` mirrors ``User.session_version``; bumping that column invalidates every
    token minted before it, which is how logout revokes a token the browser already has.
    """
    issued = int(now if now is not None else time.time())
    payload = _b64e(
        json.dumps(
            {"uid": int(user_id), "ver": int(session_version), "exp": issued + int(ttl_seconds)},
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signature = hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
    return f"{payload}.{_b64e(signature)}"


def read_session_token(secret: str, token: str, now: float | None = None) -> tuple[int, int] | None:
    """Return ``(user_id, session_version)`` when ``token`` is well formed, authentic and unexpired."""
    try:
        payload, signature_b64 = token.split(".")
        expected = hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64d(signature_b64)):
            return None
        data = json.loads(_b64d(payload).decode("utf-8"))
        if int(data["exp"]) <= int(now if now is not None else time.time()):
            return None
        return int(data["uid"]), int(data.get("ver", 0))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
