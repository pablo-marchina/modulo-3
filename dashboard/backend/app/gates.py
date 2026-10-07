"""Two gates over the modelled output.

The **release gate** asks whether the frozen ART-7 evidence is complete: the release
manifest exists and the one-shot sealed-holdout decision is final. When the live results
directory is unavailable, the committed snapshot under ``app/data/`` is used. It guards every
modelled layer and has two outcomes, open or closed.

The **post-stratification gate** additionally asks whether the plan mix backing a request is
strong enough to show. It is tri-state, because a plan share is proportionally exact but can
rest on very few census members, and the reader has to be told which case they are in:

``PASS``
    no served stratum is thin, or the thin ones carry at most
    :data:`~app.domain.PLANS_THIN_EXPOSURE_SHARE_MAX` of the served exposure, so the thin support
    is not material to what the reader is shown.
``WARN``
    thin strata carry more than that share of the served exposure. Rows are served, each carrying
    its own ``support_n`` and ``support_level``, so the caveat travels with the data.
``BLOCK``
    nothing can be served: the release gate is closed, no plan mix is loaded for the period,
    or the requested slice matches no stratum at all.

Both are evaluated per request, so narrowing to a well-covered municipality can turn a ``WARN``
into a ``PASS``.
"""

import json
from dataclasses import dataclass

from . import art7
from .domain import GATE_STATUSES, MIN_CENSUS_SUPPORT, PLANS_THIN_EXPOSURE_SHARE_MAX

BLOCKED = "BLOCK"
PASSED = "PASS"
WARNED = "WARN"


@dataclass(frozen=True)
class GateStatus:
    """A tri-state gate outcome with the reason that produced it."""

    status: str
    reason: str

    def __post_init__(self) -> None:
        if self.status not in GATE_STATUSES:
            raise ValueError(f"gate status must be one of {GATE_STATUSES}, got {self.status!r}")

    @property
    def open(self) -> bool:
        """Whether the layer may be served. ``WARN`` still serves rows, so it counts as open."""
        return self.status != BLOCKED

    def as_dict(self) -> dict:
        return {"status": self.status, "available": self.open, "reason": self.reason}


class GateClosedError(Exception):
    def __init__(self, status: GateStatus) -> None:
        super().__init__(status.reason)
        self.status = status


def _live_status() -> GateStatus:
    if not art7.release_manifest_path().exists():
        return GateStatus(BLOCKED, "art7 release manifest is missing")
    try:
        lock = json.loads(art7.holdout_lock_path().read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return GateStatus(BLOCKED, f"sealed holdout lock is unreadable: {error}")
    decision = lock.get("holdout_decision") or {}
    if decision.get("status") != "final":
        return GateStatus(BLOCKED, "sealed holdout decision is not final")
    return GateStatus(
        PASSED, "release manifest present and sealed holdout decision is final"
    )


def _bundled_status() -> GateStatus | None:
    snapshot = art7.BUNDLED_GATE_SNAPSHOT
    if not snapshot.exists():
        return None
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return GateStatus(BLOCKED, f"bundled gate snapshot is unreadable: {error}")
    return GateStatus(
        PASSED if data.get("open") else BLOCKED,
        str(data.get("reason", "bundled gate snapshot")),
    )


def evaluate_release_gate() -> GateStatus:
    if art7.results_dir_available():
        return _live_status()
    bundled = _bundled_status()
    if bundled is not None:
        return bundled
    return GateStatus(
        BLOCKED, "art7 results directory and bundled gate snapshot are both missing"
    )


def require_open_gate() -> GateStatus:
    status = evaluate_release_gate()
    if not status.open:
        raise GateClosedError(status)
    return status


def evaluate_plans_gate(
    *,
    strata: int,
    thin_strata: int,
    thin_exposure: float,
    served_exposure: float,
    period_code: str | None,
    mix_loaded: bool,
    release: GateStatus | None = None,
) -> GateStatus:
    """Grade the plan layer for one request's filtered slice.

    ``strata`` and ``thin_strata`` count distinct (municipality, sex, age bucket) cells, and
    the exposure figures are the V2 exposure those cells carry, so the reason can state how
    much of what the reader is looking at rests on thin support.
    """
    release = release if release is not None else evaluate_release_gate()
    if not release.open:
        return release
    if not mix_loaded:
        return GateStatus(
            BLOCKED,
            f"no plan mix is loaded for period {period_code or 'the current period'}",
        )
    if strata == 0:
        return GateStatus(BLOCKED, "the requested slice matches no census stratum")
    if thin_strata == 0:
        return GateStatus(
            PASSED,
            f"all {strata} served strata carry at least {MIN_CENSUS_SUPPORT} census members",
        )
    # Thickness is graded by the exposure at stake, not by the count of thin strata: on 202507
    # 70% of the strata are thin but hold only 1.1% of the exposure, so a count rule warns almost
    # always and says nothing. A warning means the thin support is material to the served slice.
    share = (thin_exposure / served_exposure) if served_exposure else 0.0
    if share <= PLANS_THIN_EXPOSURE_SHARE_MAX:
        return GateStatus(
            PASSED,
            f"{thin_strata} of {strata} served strata rest on fewer than {MIN_CENSUS_SUPPORT} "
            f"census members but carry only {share * 100:.1f}% of the served exposure "
            f"(at most {PLANS_THIN_EXPOSURE_SHARE_MAX * 100:.0f}%)",
        )
    return GateStatus(
        WARNED,
        f"{thin_strata} of {strata} served strata rest on fewer than {MIN_CENSUS_SUPPORT} "
        f"census members, covering {share * 100:.1f}% of the served exposure "
        f"(more than {PLANS_THIN_EXPOSURE_SHARE_MAX * 100:.0f}%)",
    )
