"""Release/holdout gate.

`/plans` is served only when the frozen ART-7 evidence is complete: the release
manifest exists and the one-shot sealed-holdout decision is final. When the live
results directory is unavailable, the committed snapshot under `app/data/` is used.
"""

import json
from dataclasses import dataclass

from . import art7


@dataclass(frozen=True)
class GateStatus:
    open: bool
    reason: str


class GateClosedError(Exception):
    def __init__(self, status: GateStatus) -> None:
        super().__init__(status.reason)
        self.status = status


def _live_status() -> GateStatus:
    if not art7.release_manifest_path().exists():
        return GateStatus(False, "art7 release manifest is missing")
    try:
        lock = json.loads(art7.holdout_lock_path().read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return GateStatus(False, f"sealed holdout lock is unreadable: {error}")
    decision = lock.get("holdout_decision") or {}
    if decision.get("status") != "final":
        return GateStatus(False, "sealed holdout decision is not final")
    return GateStatus(True, "release manifest present and sealed holdout decision is final")


def _bundled_status() -> GateStatus | None:
    snapshot = art7.BUNDLED_GATE_SNAPSHOT
    if not snapshot.exists():
        return None
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return GateStatus(False, f"bundled gate snapshot is unreadable: {error}")
    return GateStatus(bool(data.get("open")), str(data.get("reason", "bundled gate snapshot")))


def evaluate_release_gate() -> GateStatus:
    if art7.results_dir_available():
        return _live_status()
    bundled = _bundled_status()
    if bundled is not None:
        return bundled
    return GateStatus(False, "art7 results directory and bundled gate snapshot are both missing")


def require_open_gate() -> GateStatus:
    status = evaluate_release_gate()
    if not status.open:
        raise GateClosedError(status)
    return status
