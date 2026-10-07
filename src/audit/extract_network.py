#!/usr/bin/env python3
"""Re-extract the partner market-share network for Artifact 8 (#207).

Keeps the plan and provider identifiers the previous interim build dropped -- ``ID_PLANO``,
``CD_PLANO``, ``CD_OPERADORA``, ``CD_CNES``, ``NM_ESTABELECIMENTO_SAUDE``, ``CD_MUNICIPIO``,
``SG_UF`` -- and renames ``MARKET_SHARE_PCT`` to ``MARKET_SHARE_PCT_RAW``, with **no averaging
across plans**. The older pipeline dropped the plan axis and averaged ``MARKET_SHARE_PCT`` over
every duplicate operator-provider row, which is exactly what the gate cards need to avoid.

The output is PARTNER_CONFIDENTIAL and stays under the Git-ignored ``data/interim/network/``
tree; nothing is committed here.

Usage
    pixi run extract-network
    python src/audit/extract_network.py --repo .
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from network_common import (  # noqa: E402
    HOSPITALAR_RAW,
    NAO_HOSPITALAR_RAW,
    NETWORK_HOSPITALAR_REL,
    NETWORK_NAO_HOSPITALAR_REL,
    NORTH_STATES,
    REPO_ROOT,
)

# Raw columns read from the partner export, by source family. The hospitalar file carries the
# plan axis; the non-hospitalar file does not, so its plan columns are simply absent.
HOSPITALAR_USECOLS = [
    "SG_UF", "CD_OPERADORA", "ID_PLANO", "CD_PLANO", "CD_CNES",
    "NM_ESTABELECIMENTO_SAUDE", "CD_MUNICIPIO", "NM_REGIAO", "MARKET_SHARE_PCT", "MARKET_SHARE_PCT_INT",
]
NAO_HOSPITALAR_USECOLS = [
    "SG_UF", "CD_OPERADORA", "CD_CNES", "NM_ESTABELECIMENTO_SAUDE",
    "CD_MUNICIPIO", "NM_REGIAO", "MARKET_SHARE_PCT", "MARKET_SHARE_PCT_INT",
]

HOSPITALAR_OUT = [
    "SG_UF", "CD_OPERADORA", "ID_PLANO", "CD_PLANO", "CD_CNES",
    "NM_ESTABELECIMENTO_SAUDE", "CD_MUNICIPIO", "MARKET_SHARE_PCT_RAW", "MARKET_SHARE_PCT_INT",
]
NAO_HOSPITALAR_OUT = [
    "SG_UF", "CD_OPERADORA", "CD_CNES", "NM_ESTABELECIMENTO_SAUDE",
    "CD_MUNICIPIO", "MARKET_SHARE_PCT_RAW", "MARKET_SHARE_PCT_INT",
]


def normalise_chunk(chunk, out_columns, north_states=NORTH_STATES):
    """Filter to the North and rename the raw share column; no aggregation of any kind."""
    chunk = chunk.loc[chunk["NM_REGIAO"].notna()]
    chunk = chunk.loc[chunk["SG_UF"].isin(north_states)].copy()
    chunk = chunk.rename(columns={"MARKET_SHARE_PCT": "MARKET_SHARE_PCT_RAW"})
    chunk["MARKET_SHARE_PCT_RAW"] = chunk["MARKET_SHARE_PCT_RAW"].astype(float)
    return chunk[out_columns]


def extract_source(raw_path: Path, out_columns, usecols, north_states=NORTH_STATES, chunksize=500_000):
    import pandas as pd

    chunks = []
    for chunk in pd.read_csv(
        raw_path,
        sep=";",
        encoding="utf-8-sig",
        usecols=usecols,
        dtype={"CD_OPERADORA": "string", "CD_PLANO": "string", "CD_MUNICIPIO": "string"},
        chunksize=chunksize,
    ):
        chunks.append(normalise_chunk(chunk, out_columns, north_states))
    if not chunks:
        raise ValueError(f"{raw_path} produced no rows")
    # Exact duplicates only; no groupby/mean, so a plan's own share is never averaged away.
    return pd.concat(chunks, ignore_index=True).drop_duplicates(ignore_index=True)


def _selfcheck() -> None:
    import pandas as pd

    raw = pd.DataFrame(
        [
            # two rows for the same (operator, plan, provider): kept as two, never averaged
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
             "CD_CNES": "999", "NM_ESTABELECIMENTO_SAUDE": "HOSP A", "CD_MUNICIPIO": "110001",
             "NM_REGIAO": "Norte", "MARKET_SHARE_PCT": "25.0", "MARKET_SHARE_PCT_INT": "250"},
            {"SG_UF": "AC", "CD_OPERADORA": "0001", "ID_PLANO": "10", "CD_PLANO": "111",
             "CD_CNES": "999", "NM_ESTABELECIMENTO_SAUDE": "HOSP A", "CD_MUNICIPIO": "110001",
             "NM_REGIAO": "Norte", "MARKET_SHARE_PCT": "25.0", "MARKET_SHARE_PCT_INT": "250"},
            # wrong region: dropped
            {"SG_UF": "SP", "CD_OPERADORA": "0002", "ID_PLANO": "20", "CD_PLANO": "222",
             "CD_CNES": "888", "NM_ESTABELECIMENTO_SAUDE": "HOSP B", "CD_MUNICIPIO": "350000",
             "NM_REGIAO": "Sudeste", "MARKET_SHARE_PCT": "10.0", "MARKET_SHARE_PCT_INT": "100"},
            # truncated row: dropped
            {"SG_UF": "AC", "CD_OPERADORA": "0003", "ID_PLANO": None, "CD_PLANO": None,
             "CD_CNES": "777", "NM_ESTABELECIMENTO_SAUDE": "HOSP C", "CD_MUNICIPIO": "110001",
             "NM_REGIAO": None, "MARKET_SHARE_PCT": "5.0", "MARKET_SHARE_PCT_INT": "50"},
        ]
    )
    out = normalise_chunk(raw, HOSPITALAR_OUT)
    assert list(out.columns) == HOSPITALAR_OUT
    assert len(out) == 2, len(out)  # SP and the truncated row dropped; duplicates kept
    assert out["MARKET_SHARE_PCT_RAW"].tolist() == [25.0, 25.0]
    assert out["CD_PLANO"].notna().all()
    print("extract_network self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Re-extract the market-share network (#207).")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    out_dir = repo / NETWORK_HOSPITALAR_REL
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    hospitalar = extract_source(repo / HOSPITALAR_RAW, HOSPITALAR_OUT, HOSPITALAR_USECOLS)
    h_path = repo / NETWORK_HOSPITALAR_REL
    hospitalar.to_csv(h_path, index=False)
    print(f"[hospitalar] {len(hospitalar):,} rows -> {h_path.relative_to(repo)}")

    nao = extract_source(repo / NAO_HOSPITALAR_RAW, NAO_HOSPITALAR_OUT, NAO_HOSPITALAR_USECOLS)
    n_path = repo / NETWORK_NAO_HOSPITALAR_REL
    nao.to_csv(n_path, index=False)
    print(f"[nao_hospitalar] {len(nao):,} rows -> {n_path.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
