"""Enforcement of the PARTNER_CONFIDENTIAL boundary.

Nothing derived from the partner's market-share export may be loaded into Neon.
This module is the single place that decides what counts as partner-confidential.
"""

from collections.abc import Iterable
from pathlib import Path

FORBIDDEN_COLUMNS = frozenset(
    {
        "MARKET_SHARE_PCT",
        "MARKET_SHARE_PCT_INT",
        "CD_CNES",
        "NM_ESTABELECIMENTO_SAUDE",
    }
)

FORBIDDEN_PATH_MARKERS = (
    "data/raw/partner",
    "data/interim/market_share",
    "data/interim/market_structure",
)


class PartnerConfidentialError(ValueError):
    """Raised when partner-confidential content reaches the dashboard store."""


def offending_columns(columns: Iterable[str]) -> list[str]:
    return sorted({column for column in columns if column.upper() in FORBIDDEN_COLUMNS})


def assert_public_columns(columns: Iterable[str]) -> None:
    offending = offending_columns(columns)
    if offending:
        raise PartnerConfidentialError(
            f"refusing PARTNER_CONFIDENTIAL column(s): {', '.join(offending)}"
        )


def assert_public_path(path: str | Path) -> None:
    normalized = str(path).replace("\\", "/").lower()
    for marker in FORBIDDEN_PATH_MARKERS:
        if marker in normalized:
            raise PartnerConfidentialError(
                f"refusing PARTNER_CONFIDENTIAL source path: {path}"
            )
