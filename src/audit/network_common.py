"""Shared helpers for the Artifact 8 identifier and network gates (#207).

The gates decide whether the partner's market-share network can support the plan and provider
layers at all. Everything here is the plumbing the two audit modules share: the versioned
thresholds, the network reader, the census plan exposure the identifier match is weighted by,
and the guard that keeps provider names out of every committed report.

The network data itself is PARTNER_CONFIDENTIAL: it lives under the Git-ignored tree and only
counts reach ``assets/data_quality/``.
"""

from __future__ import annotations

import json
from pathlib import Path

AUDIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = AUDIT_DIR.parents[1]

REFERENCE_MONTH = "202507"
NORTH_STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")
DENTAL_ONLY_COVERAGE = "Odontológico"

PLAN_KEYS = ("CD_OPERADORA", "CD_PLANO")
PROVIDER_NAME_COLUMN = "NM_ESTABELECIMENTO_SAUDE"

GATES_CONFIG_REL = Path("config") / "gates_v2.json"
# Both gates grade the hospitalar export only: it is the file that carries the plan axis. The
# non-hospitalar export has no plan column, so it is extracted for completeness but never graded.
GRADED_SCOPE = "hospitalar network only; the non-hospitalar export is extracted but not graded"
# What may be committed. The counts below are aggregates (operator/plan counts, providers per
# plan), with no provider name or identifier; the #207 scope asks for counts-only reports under
# assets/data_quality/, and the §4.1.8 privacy update (#214) classifies this content.
CLASSIFICATION_NOTE = (
    "Aggregate counts only; no provider names or identifiers. Derived from the "
    "PARTNER_CONFIDENTIAL export. Committing these counts is requested by the #207 scope; the "
    "§4.1.8 privacy update (#214) has not classified this content yet."
)
PARTNER_RAW_DIR = Path("data") / "raw" / "partner" / "extracted"
NETWORK_DIR = Path("data") / "interim" / "network"
HOSPITALAR_RAW = PARTNER_RAW_DIR / "market_share_hospitalar_todas_ufs.csv"
NAO_HOSPITALAR_RAW = PARTNER_RAW_DIR / "market_share_nao_hospitalar_todas_ufs.csv"
NETWORK_HOSPITALAR_REL = NETWORK_DIR / f"market_share_network_{REFERENCE_MONTH}.csv"
NETWORK_NAO_HOSPITALAR_REL = NETWORK_DIR / f"market_share_network_nao_hospitalar_{REFERENCE_MONTH}.csv"
CENSUS_ZIPS_DIR = Path("data") / "raw" / "ans" / "beneficiarios" / "extracted"
DATA_QUALITY_DIR = Path("assets") / "data_quality"

PASSED = "PASS"
WARNED = "WARN"
BLOCKED = "BLOCK"
# Worst last: BLOCK beats WARN beats PASS.
_SEVERITY = {PASSED: 0, WARNED: 1, BLOCKED: 2}


class GateConfigError(ValueError):
    """Raised when the committed threshold file is missing or malformed."""


def load_thresholds(repo: Path = REPO_ROOT) -> dict:
    path = Path(repo) / GATES_CONFIG_REL
    if not path.exists():
        raise GateConfigError(
            f"threshold file missing: {path}. Commit config/gates_v1.json before running the gates."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def threshold_verdict(value: float, pass_min: float, warn_min: float) -> str:
    """PASS at or above ``pass_min``, WARN at or above ``warn_min``, else BLOCK."""
    if value >= pass_min:
        return PASSED
    if value >= warn_min:
        return WARNED
    return BLOCKED


def worst_verdict(*statuses: str) -> str:
    return max(statuses, key=lambda status: _SEVERITY[status])


def read_network(path: Path):
    """Read a re-extracted network file; PANDA is imported lazily so the module stays light."""
    import pandas as pd

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"network file missing: {path}. Run `pixi run extract-network` first."
        )
    return pd.read_csv(path, dtype={"CD_MUNICIPIO": "string", "CD_PLANO": "string"})


def normalise_code(series):
    """Strip, drop a trailing ``.0`` and leading zeros, so ``0000111`` matches ``111``.

    The one normalizer the identifier gate (#207) and the provider allocation (#208) share. Both
    sides of any cross-source join must use it, or a zero-padded key silently fails to match.
    """
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .str.replace(r"^0+(?=\d)", "", regex=True)
    )


def census_plan_exposure(repo: Path = REPO_ROOT, month: str = REFERENCE_MONTH):
    """Exposure per (CD_OPERADORA, CD_PLANO) from the public ICB census, dental-only dropped.

    This is the public ANS census, not the partner export, so it carries no PARTNER_CONFIDENTIAL
    content. It is the weight behind the identifier match rate.
    """
    import pandas as pd

    census_dir = Path(repo) / CENSUS_ZIPS_DIR
    iso = f"{month[:4]}_{month[4:]}"
    frames = []
    for uf in NORTH_STATES:
        path = census_dir / f"pda-024-icb-{uf}-{iso}.csv"
        if not path.exists():
            raise FileNotFoundError(f"census file missing: {path}")
        frame = pd.read_csv(
            path,
            sep=";",
            encoding="utf-8-sig",
            usecols=["CD_OPERADORA", "CD_PLANO", "COBERTURA_ASSIST_PLAN", "QT_BENEFICIARIO_ATIVO"],
            dtype={"CD_OPERADORA": "string", "CD_PLANO": "string", "COBERTURA_ASSIST_PLAN": "string"},
        )
        frame = frame.loc[frame["COBERTURA_ASSIST_PLAN"] != DENTAL_ONLY_COVERAGE]
        frames.append(frame)
    if not frames:
        raise ValueError("no census frames were read")
    census = pd.concat(frames, ignore_index=True)
    census["CD_OPERADORA"] = census["CD_OPERADORA"].str.strip()
    census["CD_PLANO"] = census["CD_PLANO"].str.strip()
    grouped = (
        census.dropna(subset=list(PLAN_KEYS))
        .groupby(list(PLAN_KEYS), as_index=False)["QT_BENEFICIARIO_ATIVO"]
        .sum()
        .rename(columns={"QT_BENEFICIARIO_ATIVO": "exposure"})
    )
    return grouped


def collect_provider_names(network) -> list[str]:
    """Distinct provider names, used only to prove none reaches a committed report."""
    if PROVIDER_NAME_COLUMN not in network.columns:
        return []
    return sorted({str(name) for name in network[PROVIDER_NAME_COLUMN].dropna().unique()})


def assert_no_provider_names(text: str, provider_names) -> None:
    for name in provider_names:
        candidate = str(name)
        if candidate and candidate in text:
            raise ValueError(f"provider name leaked into a committed report: {candidate!r}")


def write_report(path: Path, text: str, provider_names) -> Path:
    """Write a counts-only committed report, after the provider-name guard passes."""
    assert_no_provider_names(text, provider_names)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_combined_gate(repo: Path = REPO_ROOT, month: str = REFERENCE_MONTH) -> Path:
    """Fold the two per-gate reports into the single verdict the next card branches on.

    Reads whichever per-gate reports exist (``identifier_compatibility_*`` and
    ``network_semantics_*``) and writes ``network_gates_<month>.json``. Idempotent, so each gate
    can call it after writing its own report.
    """
    directory = Path(repo) / DATA_QUALITY_DIR
    gates = {}
    for name in ("identifier_compatibility", "network_semantics"):
        path = directory / f"{name}_{month}.json"
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
            gates[name] = {"verdict": payload["verdict"], "reason": payload["reason"]}
    verdict = worst_verdict(*(gate["verdict"] for gate in gates.values())) if gates else BLOCKED
    combined = {
        "gate": "network_gates",
        "reference_month": month,
        "graded_scope": GRADED_SCOPE,
        "classification": CLASSIFICATION_NOTE,
        "verdict": verdict,
        "gates": gates,
    }
    out = directory / f"network_gates_{month}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")
    return out
