import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .gates import GateStatus, require_open_gate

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


def require_gate() -> GateStatus:
    """The release gate, for the modelled layers that have no data-quality dimension.

    ``/plans`` does not use this. It reports ``BLOCK`` inside its own envelope rather than
    raising, so a client renders the layer's state and reason from a single response.
    """
    return require_open_gate()
