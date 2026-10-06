"""Frozen-protocol machinery for the temporal forecasting extension (plan v3).

The golden rule (plan v3, header): no `[FILL IN]` may be defined after any run on validation or
final data. This module holds the protocol values, distinguishes the decided ones from the still
open `[FILL IN]` ones, and refuses a validation/final run until the protocol is frozen (§13).

Decided now (E0 decisions agreed for this study):
    series grain      state x service x age_bucket x sex   (matches the benchmark stratum)
    target            rate_per_1000
    layout            H=1, step=1; dev 202501-202508, val 202509-202511, final 202512
    seasonality       non-seasonal (season_length=1); 12 months < 2 seasonal cycles

Everything else is a `[FILL IN]` and stays `None` until E0 freezes it in
`config/temporal_protocol_v3.json`.
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOL_PATH = Path("config") / "temporal_protocol_v3.json"

SERIES_KEYS = ["SG_UF_BENEFICIARIO", "category", "age_bucket", "SEXO"]
TARGET_COLUMN = "rate_per_1000"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
CLAIM_COUNT_COLUMN = "claim_count"
MONTH_COLUMN = "reference_month"
RATE_SCALE = 1000.0

# Stages and the data they are allowed to touch (plan §9).
STAGE_DATA = {
    "e0": "history",
    "e1": "development",
    "e2": "validation",
    "e3": "validation",
    "e4": "validation",
    "e5": "validation",
    "final": "final",
}
# Stages that may never run before the protocol is frozen.
FROZEN_ONLY_STAGES = {"e2", "e3", "e4", "e5", "final"}

# The fields that must be resolved at the E0 freeze. Values `None` are still `[FILL IN]`.
FILL_IN_FIELDS = (
    "min_observations",
    "min_seasonal_cycles",
    "sanity_cap_k",
    "tie_epsilon",
    "gate_min_improvement",
    "max_finalists",
    "adoption_min_ci_lower",
    "adoption_min_win_rate",
    "adoption_windows_reproduced",
    "adoption_max_failure_share",
    "adoption_max_gain_concentration",
    "adoption_max_horizon_degradation",
    "compute_budget_seconds",
    "refit_cadence_cycles",
    "shadow_cycles",
    "rollback_worsening_pct",
    "rollback_consecutive_cycles",
    "n_bootstrap",
    "ci_level",
)


class ProtocolError(RuntimeError):
    """The protocol is not frozen and the requested stage is not allowed."""


@dataclass(frozen=True)
class Protocol:
    # --- decided at E0 for this study ---
    reference_months: tuple[str, ...] = tuple(f"2025{m:02d}" for m in range(1, 13))
    dev_months: tuple[str, ...] = tuple(f"2025{m:02d}" for m in range(1, 9))
    val_months: tuple[str, ...] = ("202509", "202510", "202511")
    final_months: tuple[str, ...] = ("202512",)
    series_keys: tuple[str, ...] = tuple(SERIES_KEYS)
    target: str = TARGET_COLUMN
    horizon: int = 1
    step: int = 1
    season_length: int = 1  # non-seasonal: 12 months < 2 seasonal cycles
    # --- §17 open questions, resolved at E0 ---
    benchmark_definition: str = "pooled_training_window"  # or "official_july"
    weight_source: str = "origin_exposure"
    bootstrap_cluster: str = "series"  # or "state"
    cold_start_universe: str = "per_window_active_with_common_subset"
    # --- [FILL IN] at the E0 freeze ---
    min_observations: int | None = None
    min_seasonal_cycles: int | None = None
    sanity_cap_k: float | None = None
    tie_epsilon: float | None = None
    gate_min_improvement: float | None = None
    max_finalists: int | None = None
    adoption_min_ci_lower: float | None = None
    adoption_min_win_rate: float | None = None
    adoption_windows_reproduced: tuple[int, int] | None = None  # (K, N)
    adoption_max_failure_share: float | None = None
    adoption_max_gain_concentration: float | None = None
    adoption_max_horizon_degradation: float | None = None
    compute_budget_seconds: float | None = None
    refit_cadence_cycles: int | None = None
    shadow_cycles: int | None = None
    rollback_worsening_pct: float | None = None
    rollback_consecutive_cycles: int | None = None
    n_bootstrap: int | None = None
    ci_level: float | None = None
    seed: int = 42

    def unresolved(self) -> list[str]:
        return [name for name in FILL_IN_FIELDS if getattr(self, name) is None]

    def is_frozen(self) -> bool:
        return not self.unresolved()

    def assert_stage_allowed(self, stage: str) -> None:
        """Refuse a validation/final stage while any `[FILL IN]` remains (plan §13)."""
        if stage in FROZEN_ONLY_STAGES and not self.is_frozen():
            raise ProtocolError(
                f"stage {stage!r} touches validation/final data but the protocol is not frozen; "
                f"resolve these at E0 first: {', '.join(self.unresolved())}"
            )


def load_protocol(path: Path | None = None) -> Protocol:
    """Load the protocol, letting `config/temporal_protocol_v3.json` override the defaults."""
    resolved = (REPO_ROOT / (path or PROTOCOL_PATH))
    if not resolved.exists():
        return Protocol()
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    known = {f.name for f in dataclasses.fields(Protocol)}
    overrides = {k: v for k, v in payload.items() if k in known}
    for tuple_field in ("reference_months", "dev_months", "val_months", "final_months", "series_keys"):
        if tuple_field in overrides and overrides[tuple_field] is not None:
            overrides[tuple_field] = tuple(overrides[tuple_field])
    if "adoption_windows_reproduced" in overrides and overrides["adoption_windows_reproduced"] is not None:
        overrides["adoption_windows_reproduced"] = tuple(overrides["adoption_windows_reproduced"])
    return Protocol(**overrides)


def _selfcheck() -> None:
    p = Protocol()
    assert p.horizon == 1 and p.step == 1
    assert p.dev_months and p.val_months and p.final_months
    assert set(p.dev_months).isdisjoint(p.val_months)
    assert set(p.val_months).isdisjoint(p.final_months)
    # unresolved FILL IN fields block validation/final but not development.
    assert not p.is_frozen()
    p.assert_stage_allowed("e0")
    p.assert_stage_allowed("e1")
    for stage in ("e2", "e5", "final"):
        try:
            p.assert_stage_allowed(stage)
        except ProtocolError:
            pass
        else:
            raise AssertionError(f"stage {stage} ran without a frozen protocol")
    # a fully filled protocol is frozen.
    filled = dataclasses.replace(
        p,
        min_observations=4,
        min_seasonal_cycles=2,
        sanity_cap_k=10.0,
        tie_epsilon=1e-9,
        gate_min_improvement=0.02,
        max_finalists=3,
        adoption_min_ci_lower=0.0,
        adoption_min_win_rate=0.5,
        adoption_windows_reproduced=(2, 3),
        adoption_max_failure_share=0.1,
        adoption_max_gain_concentration=0.5,
        adoption_max_horizon_degradation=0.1,
        compute_budget_seconds=60.0,
        refit_cadence_cycles=1,
        shadow_cycles=3,
        rollback_worsening_pct=0.1,
        rollback_consecutive_cycles=2,
        n_bootstrap=2000,
        ci_level=0.95,
    )
    assert filled.is_frozen()
    filled.assert_stage_allowed("final")
    print("protocol self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        proto = load_protocol()
        print(f"frozen={proto.is_frozen()} unresolved={proto.unresolved()}")
