#!/usr/bin/env python3
"""Provider allocation scenario for Artifact 8 (#208): plan x origin municipality x provider x service.

Take the plan-city potential written by #206 (`outputs/business/post_stratified_plan_city_202507.csv`)
and split each `(CD_OPERADORA, CD_PLANO, CD_MUNICIPIO, category)` profile across the providers the
partner's market-share network declares for that plan cell, at the plan x origin municipality x
provider x service grain the card fixes. The provider share is normalized within the plan and the
declared universe: `share_within_plan = raw / declared_sum`, so a profile's provider rows sum to the
profile potential. The part of the true universe the export does not declare is carried as
`out_of_scope_share = 1 - declared_sum` (a caveat on every row, not a redistribution), and a plan
cell with no declared provider at all is unallocated: nothing is invented for it.

This is a **scenario**, never a verified capability. Every row carries
`evidence_type=SCENARIO_ALLOCATED`, `approximate_static_snapshot=true` and
`service_capability_verified=false`, plus the gate status. The network is a static, approximate
snapshot; the plan-city potential already carries its own `plan_behavior_modeled=false` and
`post_stratification_assumption=shared_rate_within_profile` columns from #206.

Gate rule (from the card and the runbook): the scenario runs only if the #207 identifier/network
gate is PASS or WARN. If the gate is BLOCK the script writes the reason to
`outputs/business/provider_allocation_blocked_202507.md` and stops; the dashboard shows plans by
city instead. The real 202507 gate is BLOCK, so today the script only exercises this stop path.

PARTNER_CONFIDENTIAL: the provider name column `NM_ESTABELECIMENTO_SAUDE` is never read into an
analysis frame and never written. Providers are identified by `CD_CNES` alone. Every output stays
under the git-ignored `outputs/` tree; nothing is committed.

Outputs
    outputs/business/provider_allocation_202507.csv          the scenario rows (git-ignored, *.csv)
    outputs/business/provider_allocation_blocked_202507.md    the BLOCK reason (git-ignored, *.md)

Usage
    pixi run allocate-provider
    python src/business/allocate_provider_potential.py --selfcheck
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# `network_common` holds the gate reader's shared constants and the provider-name guard. Add the
# audit directory so the import resolves exactly as the #207 modules and tests do.
_AUDIT_DIR = str(Path(__file__).resolve().parents[1] / "audit")
if _AUDIT_DIR not in sys.path:
    sys.path.insert(0, _AUDIT_DIR)
from network_common import (  # noqa: E402
    DATA_QUALITY_DIR,
    NETWORK_HOSPITALAR_REL,
    REPO_ROOT,
    assert_no_provider_names,
    load_thresholds,
    normalise_code,
)

REFERENCE_MONTH = "202507"

# Gate inputs/outputs (relative to --repo).
GATE_REL = DATA_QUALITY_DIR / f"network_gates_{REFERENCE_MONTH}.json"
BLOCKED_OUT = Path("outputs") / "business" / f"provider_allocation_blocked_{REFERENCE_MONTH}.md"

# #206's plan-city potential, the input the allocation splits.
PLAN_CITY_REL = Path("outputs") / "business" / f"post_stratified_plan_city_{REFERENCE_MONTH}.csv"
SCENARIO_OUT = Path("outputs") / "business" / f"provider_allocation_{REFERENCE_MONTH}.csv"

ALLOWED_GATE_VERDICTS = ("PASS", "WARN")

MUNICIPALITY_COLUMN = "CD_MUNICIPIO"
STATE_COLUMN = "SG_UF"
SERVICE_COLUMN = "category"
PROVIDER_COLUMN = "CD_CNES"
PROVIDER_NAME_COLUMN = "NM_ESTABELECIMENTO_SAUDE"
SHARE_RAW_COLUMN = "MARKET_SHARE_PCT_RAW"
POTENTIAL_COLUMN = "predicted_expected_events"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"

# The plan cell is the unit the network declares shares in, and the profile adds the service that
# the plan-city potential splits by.
PLAN_CELL_KEYS = ["CD_OPERADORA", "CD_PLANO", MUNICIPALITY_COLUMN]
PROFILE_KEYS = [*PLAN_CELL_KEYS, SERVICE_COLUMN]

# The scenario flags, stamped on every row.
EVIDENCE_TYPE = "SCENARIO_ALLOCATED"
APPROXIMATE_STATIC_SNAPSHOT = True
SERVICE_CAPABILITY_VERIFIED = False

# Conservation tolerance, matching #206: the run aborts, nothing is clipped or repaired.
CONSERVATION_ATOL = 1e-6
CONSERVATION_RTOL = 1e-9

# A cell whose declared shares do not clear this is treated as undeclared (no provider to name).
SHARE_TOLERANCE = 0.01

# Network columns read: deliberately excludes `NM_ESTABELECIMENTO_SAUDE`.
NETWORK_USECOLS = [
    STATE_COLUMN,
    "CD_OPERADORA",
    "CD_PLANO",
    MUNICIPALITY_COLUMN,
    PROVIDER_COLUMN,
    SHARE_RAW_COLUMN,
]
PLAN_CITY_USECOLS = [
    STATE_COLUMN,
    "CD_OPERADORA",
    "CD_PLANO",
    MUNICIPALITY_COLUMN,
    SERVICE_COLUMN,
    EXPOSURE_COLUMN,
    POTENTIAL_COLUMN,
]
OUTPUT_COLUMNS = [
    "reference_month",
    STATE_COLUMN,
    "CD_OPERADORA",
    "CD_PLANO",
    MUNICIPALITY_COLUMN,
    SERVICE_COLUMN,
    PROVIDER_COLUMN,
    "provider_potential_events",
    "plan_city_potential_events",
    "share_within_plan",
    "declared_share",
    "out_of_scope_share",
    "over_declared_share",
    "gate_status",
    "approximate_static_snapshot",
    "service_capability_verified",
    "evidence_type",
]


def load_gate(path: Path = REPO_ROOT / GATE_REL) -> dict:
    """Read the combined #207 gate report the card branches on."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"combined gate report missing: {path}. Run `pixi run network-gates` first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def gate_allows(verdict: str) -> bool:
    return verdict in ALLOWED_GATE_VERDICTS


def render_blocked(gate: dict, month: str | None = None) -> str:
    """The card's BLOCK stop: state the gate reason and point at the plans-by-city fallback."""
    month = month or gate.get("reference_month") or REFERENCE_MONTH
    reasons = []
    for name, payload in sorted(gate.get("gates", {}).items()):
        verdict = payload.get("verdict", "BLOCK")
        reason = payload.get("reason", "no reason recorded")
        reasons.append(f"- `{name}`: **{verdict}** -- {reason}")
    reason_block = "\n".join(reasons) if reasons else "- (no per-gate detail in the report)"
    return (
        f"# Provider allocation scenario -- BLOCKED -- {month} (issue #208)\n\n"
        f"The identifier and network gate (#207) returned **{gate.get('verdict', 'BLOCK')}**, so the "
        "provider allocation scenario does not run. This is the card's own stop rule: on BLOCK the "
        "run writes the reason and stops, and the dashboard shows plans by city instead.\n\n"
        "Gate detail:\n\n"
        f"{reason_block}\n\n"
        f"Source: `{GATE_REL.as_posix()}`. This file is local only (git-ignored).\n"
    )


def load_plan_city_potential(path: Path) -> pd.DataFrame:
    """Plan-city potential aggregated to the plan x origin municipality x service grain.

    #206 writes one row per plan x city x service x age bucket x sex; the provider network carries
    no age/sex axis, so the allocation grain sums the potential over age and sex.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"plan-city potential missing: {path}. Run `pixi run post-stratify-plan` first."
        )
    frame = pd.read_csv(
        path,
        usecols=PLAN_CITY_USECOLS,
        dtype={
            "CD_OPERADORA": "string",
            "CD_PLANO": "string",
            MUNICIPALITY_COLUMN: "string",
            SERVICE_COLUMN: "string",
            STATE_COLUMN: "string",
        },
    )
    # Both sides of the join use the gate's normalizer (leading zeros stripped), so a zero-padded
    # plan-city key and a zero-padded network key still meet.
    for column in ("CD_OPERADORA", "CD_PLANO", MUNICIPALITY_COLUMN):
        frame[column] = normalise_code(frame[column])
    frame[POTENTIAL_COLUMN] = pd.to_numeric(frame[POTENTIAL_COLUMN], errors="raise")
    frame[EXPOSURE_COLUMN] = pd.to_numeric(frame[EXPOSURE_COLUMN], errors="raise")
    grouped = (
        frame.groupby(PROFILE_KEYS, as_index=False, dropna=False, observed=True)
        .agg(
            **{
                STATE_COLUMN: (STATE_COLUMN, "first"),
                "plan_city_potential_events": (POTENTIAL_COLUMN, "sum"),
                "plan_city_exposure": (EXPOSURE_COLUMN, "sum"),
            }
        )
    )
    return grouped


def load_network_shares(path: Path, tolerance: float = SHARE_TOLERANCE):
    """Provider shares per plan cell, normalized within the declared universe.

    Returns ``(providers, cells)``. ``providers`` holds one row per declared provider with
    ``share_within_plan = raw / declared_sum``; ``cells`` holds the per-cell ``declared_sum`` and its
    out-of-scope/over-declared fractions, undeclared cells included. The provider name column is not
    read at all.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"network file missing: {path}. Run `pixi run extract-network` first."
        )
    network = pd.read_csv(
        path,
        usecols=NETWORK_USECOLS,
        dtype={
            "CD_OPERADORA": "string",
            "CD_PLANO": "string",
            MUNICIPALITY_COLUMN: "string",
            PROVIDER_COLUMN: "string",
        },
    )
    assert_no_name_column(network)
    for column in ("CD_OPERADORA", "CD_PLANO", MUNICIPALITY_COLUMN):
        network[column] = normalise_code(network[column])
    network["_share"] = pd.to_numeric(network[SHARE_RAW_COLUMN], errors="coerce") / 100.0
    # A non-finite share would multiply a zero potential into NaN, which the groupby sum skips and
    # `np.isclose(0, 0)` accepts, writing an unvalidated row. Refuse it at the source.
    non_finite = ~np.isfinite(network["_share"].to_numpy(dtype=float))
    if non_finite.any():
        raise ValueError(
            f"{int(non_finite.sum())} network row(s) carry a non-finite {SHARE_RAW_COLUMN}"
        )

    # The export repeats a provider within a plan cell; collapse it to one share before summing, or
    # the provider would count as many times as it repeats.
    provider_key = [*PLAN_CELL_KEYS, PROVIDER_COLUMN]
    dedup = network.drop_duplicates(subset=provider_key, keep="first")

    cells = (
        dedup.groupby(PLAN_CELL_KEYS, as_index=False, observed=True)["_share"]
        .sum()
        .rename(columns={"_share": "declared_sum"})
    )
    cells["declared_share"] = cells["declared_sum"].clip(upper=1.0)
    cells["out_of_scope_share"] = (1.0 - cells["declared_sum"]).clip(lower=0.0)
    cells["over_declared_share"] = (cells["declared_sum"] - 1.0).clip(lower=0.0)

    providers = dedup.merge(
        cells[PLAN_CELL_KEYS + ["declared_sum", "declared_share", "out_of_scope_share", "over_declared_share"]],
        on=PLAN_CELL_KEYS,
        how="left",
    )
    providers = providers.loc[providers["declared_sum"] > tolerance].copy()
    # declared_sum clears the tolerance, so it is never zero here.
    providers["share_within_plan"] = providers["_share"] / providers["declared_sum"]
    if not np.isfinite(providers["share_within_plan"].to_numpy(dtype=float)).all():
        raise ValueError("non-finite share_within_plan after normalization")
    return providers, cells


def assert_no_name_column(frame: pd.DataFrame) -> None:
    """The provider name must never enter an analysis frame."""
    if PROVIDER_NAME_COLUMN in frame.columns:
        raise ValueError(
            f"provider name column {PROVIDER_NAME_COLUMN!r} leaked into the analysis frame"
        )


def _normalise_profile_keys(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalise the plan-cell keys with the gate's normalizer, so both sides of a join agree.

    `load_plan_city_potential` and `load_network_shares` already do this; re-applying it here makes
    `allocate`/`reconcile_out_of_scope` robust to a caller that passes raw keys.
    """
    frame = frame.copy()
    for column in ("CD_OPERADORA", "CD_PLANO", MUNICIPALITY_COLUMN):
        if column in frame.columns:
            frame[column] = normalise_code(frame[column])
    return frame


def allocate(
    potential: pd.DataFrame,
    providers: pd.DataFrame,
    gate_status: str,
    month: str = REFERENCE_MONTH,
) -> pd.DataFrame:
    """Split each profile's potential across its declared providers.

    Undeclared plan cells (no declared provider) produce no rows: nothing is invented for them. The
    out-of-scope and over-declared fractions ride along on every provider row as caveats.
    """
    merged = _normalise_profile_keys(potential).merge(
        _normalise_profile_keys(providers),
        on=PLAN_CELL_KEYS,
        how="inner",
        suffixes=("", "_provider"),
    )
    merged["provider_potential_events"] = (
        merged["plan_city_potential_events"] * merged["share_within_plan"]
    )
    if not np.isfinite(merged["provider_potential_events"].to_numpy(dtype=float)).all():
        raise ValueError("non-finite provider potential after allocation")
    merged["reference_month"] = month
    merged["gate_status"] = gate_status
    merged["approximate_static_snapshot"] = APPROXIMATE_STATIC_SNAPSHOT
    merged["service_capability_verified"] = SERVICE_CAPABILITY_VERIFIED
    merged["evidence_type"] = EVIDENCE_TYPE
    assert_no_name_column(merged)
    return merged[OUTPUT_COLUMNS].reset_index(drop=True)


def enforce_conservation(allocated: pd.DataFrame) -> pd.DataFrame:
    """Abort unless the provider rows sum to the profile potential; return one row per profile.

    The profile is ``(CD_OPERADORA, CD_PLANO, CD_MUNICIPIO, category)``. Normalizing within the
    declared universe makes the provider rows sum to the profile potential by construction; a
    violation means the join or the normalization broke, and nothing is written.
    """
    if allocated.empty:
        return pd.DataFrame(
            columns=[*PROFILE_KEYS, "n_providers", "allocated_events", "target_events", "abs_deviation", "within_tolerance"]
        )
    grouped = allocated.groupby(PROFILE_KEYS, dropna=False, observed=True, sort=False)
    allocated_events = grouped["provider_potential_events"].sum()
    target_events = grouped["plan_city_potential_events"].first()
    deviation = (allocated_events - target_events).abs()
    within = np.isclose(
        allocated_events.to_numpy(dtype=float),
        target_events.to_numpy(dtype=float),
        atol=CONSERVATION_ATOL,
        rtol=CONSERVATION_RTOL,
    )
    if not within.all():
        bad = pd.Series(deviation.to_numpy(), index=deviation.index)[~within]
        key = bad.idxmax()
        raise ValueError(
            "conservation violated: provider rows do not sum to the plan-city potential at "
            f"{key}: allocated {float(allocated_events.loc[key])} vs target "
            f"{float(target_events.loc[key])} expected events"
        )
    profile = pd.DataFrame(
        {
            "n_providers": grouped.size(),
            "allocated_events": allocated_events,
            "target_events": target_events,
            "abs_deviation": deviation,
            "within_tolerance": within,
        }
    ).reset_index()
    return profile[[*PROFILE_KEYS, "n_providers", "allocated_events", "target_events", "abs_deviation", "within_tolerance"]]


def reconcile_out_of_scope(potential: pd.DataFrame, allocated: pd.DataFrame) -> dict:
    """Reconcile the plan-city potential: allocated vs undeclared, plus the caveated remainder.

    ``undeclared_cell_potential`` is the potential of profiles with **no** declared provider (no
    rows). ``caveated_out_of_scope_potential`` is the separate mass `Σ potential × out_of_scope_share`
    on the rescaled allocations: a partially-declared cell is fully allocated, so that mass is a
    caveat, not a subtraction. ``reconciles`` restates conservation
    (``allocated + undeclared == total``), which `enforce_conservation` already guarantees; it is a
    consistency echo, not an independent check.
    """
    potential = _normalise_profile_keys(potential)
    total = float(potential["plan_city_potential_events"].sum())
    if allocated.empty:
        allocated_total = 0.0
        allocated_profiles = potential.iloc[0:0][PROFILE_KEYS]
        caveated = 0.0
    else:
        allocated = _normalise_profile_keys(allocated)
        allocated_total = float(allocated["provider_potential_events"].sum())
        allocated_profiles = allocated[PROFILE_KEYS].drop_duplicates()
        # The caveat is per profile: one potential and one out-of-scope share per cell, not once per
        # provider row (which would multiply the mass by the provider count).
        per_profile = allocated[
            [*PROFILE_KEYS, "plan_city_potential_events", "out_of_scope_share"]
        ].drop_duplicates(PROFILE_KEYS)
        caveated = float(
            (per_profile["plan_city_potential_events"] * per_profile["out_of_scope_share"]).sum()
        )
    marked = potential.merge(allocated_profiles, on=PROFILE_KEYS, how="left", indicator=True)
    undeclared = float(
        marked.loc[marked["_merge"] == "left_only", "plan_city_potential_events"].sum()
    )
    reconciles = bool(
        np.isclose(allocated_total + undeclared, total, atol=CONSERVATION_ATOL, rtol=CONSERVATION_RTOL)
    )
    return {
        "total_potential": total,
        "allocated_potential": allocated_total,
        "undeclared_cell_potential": undeclared,
        "caveated_out_of_scope_potential": caveated,
        "reconciles": reconciles,
    }


def write_scenario(allocated: pd.DataFrame, path: Path) -> Path:
    """Write the scenario CSV (git-ignored by `*.csv`). Nothing is committed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    allocated.to_csv(path, index=False)
    return path


def write_blocked(text: str, path: Path) -> Path:
    """Write the BLOCK reason (git-ignored) so the stop is auditable locally."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _selfcheck() -> None:
    """Synthetic-only checks; never reads `data/`, safe to run in CI."""
    assert gate_allows("PASS") and gate_allows("WARN") and not gate_allows("BLOCK")

    potential = pd.DataFrame(
        [
            {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 100.0, "plan_city_exposure": 1000.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 50.0, "plan_city_exposure": 500.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 70.0, "plan_city_exposure": 700.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "category": "breast_imaging", "SG_UF": "AC", "plan_city_potential_events": 30.0, "plan_city_exposure": 300.0},
        ]
    )
    network = pd.DataFrame(
        [
            # plan 111 declares the whole universe (0.6 + 0.4)
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "1", SHARE_RAW_COLUMN: 60.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "2", SHARE_RAW_COLUMN: 40.0},
            # plan 222 under-declared (0.5 + 0.2 = 0.7) -> out_of_scope 0.3
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "1", SHARE_RAW_COLUMN: 50.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", SHARE_RAW_COLUMN: 20.0},
            # plan 333 over-declared (0.8 + 0.5 = 1.3) -> over_declared 0.3, shares rescaled
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "1", SHARE_RAW_COLUMN: 80.0},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "2", SHARE_RAW_COLUMN: 50.0},
            # plan 444 declares nothing -> undeclared, no provider rows
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "CD_CNES": "1", SHARE_RAW_COLUMN: 0.0},
        ]
    )
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        network_path = Path(tmp) / "network.csv"
        network.to_csv(network_path, index=False)
        providers, cells = load_network_shares(network_path)

    # plan 444 is undeclared: no provider rows.
    assert set(providers["CD_PLANO"]) == {"111", "222", "333"}
    assert len(providers) == 6
    # shares are normalized within the declared universe and sum to 1 per cell, over-declared too.
    sums = providers.groupby(PLAN_CELL_KEYS)["share_within_plan"].sum()
    assert np.allclose(sums.to_numpy(), 1.0)
    # out-of-scope flag: 0 for the full cell, 0.3 for the under-declared one.
    cell222 = cells.loc[cells["CD_PLANO"] == "222"].iloc[0]
    assert np.isclose(cell222["out_of_scope_share"], 0.3)
    cell111 = cells.loc[cells["CD_PLANO"] == "111"].iloc[0]
    assert np.isclose(cell111["out_of_scope_share"], 0.0)
    assert np.isclose(cell111["declared_share"], 1.0)
    # over-declared cell: over_declared 0.3, no out-of-scope, and its shares still sum to 1.
    cell333 = cells.loc[cells["CD_PLANO"] == "333"].iloc[0]
    assert np.isclose(cell333["over_declared_share"], 0.3)
    assert np.isclose(cell333["out_of_scope_share"], 0.0)
    assert np.isclose(providers.loc[providers["CD_PLANO"] == "333", "share_within_plan"].sum(), 1.0)

    allocated = allocate(potential, providers, "PASS")
    assert list(allocated.columns) == OUTPUT_COLUMNS
    # provider rows sum to the plan-city potential per profile, including the under-declared cell.
    by_profile = allocated.groupby(PROFILE_KEYS)["provider_potential_events"].sum()
    targets = (
        _normalise_profile_keys(potential)
        .set_index(PROFILE_KEYS)["plan_city_potential_events"]
        .reindex(by_profile.index)
    )
    assert np.allclose(by_profile.to_numpy(), targets.to_numpy())
    # the under-declared profile allocated its full potential (rescaling) with the caveat flagged.
    row222 = allocated.loc[allocated["CD_PLANO"] == "222"].iloc[0]
    assert np.isclose(row222["plan_city_potential_events"], 50.0)
    assert np.isclose(row222["out_of_scope_share"], 0.3)
    # flags.
    assert allocated["evidence_type"].eq(EVIDENCE_TYPE).all()
    assert allocated["approximate_static_snapshot"].eq(True).all()
    assert allocated["service_capability_verified"].eq(False).all()
    assert allocated["gate_status"].eq("PASS").all()

    conservation = enforce_conservation(allocated)
    assert conservation["within_tolerance"].all()
    assert float(conservation["abs_deviation"].max()) <= CONSERVATION_ATOL
    assert len(conservation) == 3  # plans 111, 222, 333; 444 is undeclared

    recon = reconcile_out_of_scope(potential, allocated)
    assert recon["reconciles"] is True
    assert np.isclose(recon["allocated_potential"], 220.0)  # 100 + 50 + 70
    assert np.isclose(recon["undeclared_cell_potential"], 30.0)  # plan 444, no rows
    # the caveat mass is the rescaled remainder on the under-declared cell: 50 x 0.3 = 15.
    assert np.isclose(recon["caveated_out_of_scope_potential"], 15.0)

    # empty allocation (no declared provider anywhere) reconciles with zero allocated rows.
    empty = allocate(potential, providers.iloc[0:0], "PASS")
    empty_recon = reconcile_out_of_scope(potential, empty)
    assert empty_recon["allocated_potential"] == 0.0
    assert np.isclose(empty_recon["undeclared_cell_potential"], recon["total_potential"])
    assert empty_recon["caveated_out_of_scope_potential"] == 0.0
    assert empty_recon["reconciles"] is True

    # conservation tripwire: corrupt one event so the sum no longer matches.
    broken = allocated.copy()
    broken.loc[broken.index[0], "provider_potential_events"] = (
        broken.loc[broken.index[0], "provider_potential_events"] + 1.0
    )
    try:
        enforce_conservation(broken)
    except ValueError:
        pass
    else:
        raise AssertionError("enforce_conservation accepted a broken provider sum")

    # BLOCK stop: the report states the reason and never names a provider.
    blocked = render_blocked(
        {"verdict": "BLOCK", "gates": {"network_semantics": {"verdict": "BLOCK", "reason": "2.4% declared"}}}
    )
    assert "BLOCK" in blocked and "2.4% declared" in blocked
    assert_no_provider_names(blocked, ["HOSPITAL FICTICIO"])
    try:
        assert_no_provider_names(blocked + "\nHOSPITAL FICTICIO\n", ["HOSPITAL FICTICIO"])
    except ValueError:
        pass
    else:
        raise AssertionError("assert_no_provider_names accepted a leaked name")

    # the name column is refused if it ever enters a frame.
    try:
        assert_no_name_column(pd.DataFrame({PROVIDER_NAME_COLUMN: ["X"]}))
    except ValueError:
        pass
    else:
        raise AssertionError("assert_no_name_column accepted the provider name column")

    print("allocate_provider_potential self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Provider allocation scenario (#208).")
    parser.add_argument("--selfcheck", action="store_true", help="run synthetic self-checks only")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--gate", type=Path, default=None)
    parser.add_argument("--plan-city", type=Path, default=None)
    parser.add_argument("--network", type=Path, default=None)
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="test-only override; the default writes under <repo>/outputs",
    )
    parser.add_argument(
        "--blocked-out",
        type=Path,
        default=None,
        help="test-only override; the default writes under <repo>/outputs",
    )
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    gate_path = args.gate or (repo / GATE_REL)
    plan_city = args.plan_city or (repo / PLAN_CITY_REL)
    network = args.network or (repo / NETWORK_HOSPITALAR_REL)
    out = args.out or (repo / SCENARIO_OUT)
    blocked_out = args.blocked_out or (repo / BLOCKED_OUT)

    gate = load_gate(gate_path)
    verdict = gate.get("verdict", "BLOCK")
    if not gate_allows(verdict):
        report = render_blocked(gate)
        write_blocked(report, blocked_out)
        print(f"[provider_allocation] BLOCK: the scenario does not run ({verdict}).")
        print(f"  reason -> {blocked_out}")
        return 0

    # The declared/undeclared boundary is the gate's own tolerance, read from the same config the
    # network gate used, so the allocation cannot drift from the criterion that let it run.
    thresholds = load_thresholds(repo)
    tolerance = float(thresholds["network_semantics"]["share_sum_tolerance"])

    print(f"Gate {verdict}: loading the plan-city potential and the network ...", flush=True)
    potential = load_plan_city_potential(plan_city)
    providers, _cells = load_network_shares(network, tolerance)
    allocated = allocate(potential, providers, verdict)

    print(f"Allocating {len(allocated):,} provider rows. Enforcing conservation ...", flush=True)
    conservation = enforce_conservation(allocated)
    recon = reconcile_out_of_scope(potential, allocated)
    if not recon["reconciles"]:
        raise ValueError(
            "out-of-scope reconciliation failed: allocated + undeclared != total potential"
        )

    write_scenario(allocated, out)
    print(f"  scenario -> {out}")
    print(
        f"  providers {len(allocated):,} | profiles {len(conservation):,} | "
        f"max abs deviation {float(conservation['abs_deviation'].max()):.3e}"
    )
    print(
        f"  potential {recon['total_potential']:,.1f} = allocated {recon['allocated_potential']:,.1f} "
        f"+ undeclared cells {recon['undeclared_cell_potential']:,.1f} "
        f"(caveated {recon['caveated_out_of_scope_potential']:,.1f}; "
        f"reconciles={recon['reconciles']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
