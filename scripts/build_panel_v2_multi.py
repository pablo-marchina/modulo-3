#!/usr/bin/env python3
"""Multi-year V2 panel build (fork A of the temporal extension).

Reuses the frozen 2025 recipe (`build_panel_v2_2025.py`) for an arbitrary year range, reading from
the multi-year raw tree produced by `build_multi_year_panel.py` and writing a stacked panel under
`data/interim/panel_<min>_<max>/`. The recipe is month-parameterized through
`execute_historical_cells`, so earlier years are attempted with the same pipeline; a month that does
not fit the recipe is reported BLOCK, never silently zero-filled.

    python scripts/build_panel_v2_multi.py --years 2024
    python scripts/build_panel_v2_multi.py --years 2023,2024
    python scripts/build_panel_v2_multi.py --selfcheck

Deviation to know: the split labels are carried from the locked July-2025 manifest. The temporal
study pools municipalities at the state grain and ignores the split, so this only affects provenance.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import build_monthly_panel_2025 as p1  # noqa: E402
import build_panel_v2_2025 as b2  # noqa: E402


def panel_months(years) -> list[str]:
    return [f"{year}{month:02d}" for year in years for month in range(1, 13)]


# Legacy (pre-2023) ambulatorial CONS schema differences handled for the held-out test:
# 1) it lacks REGIME_ATENDIMENTO (added empty); 2) it uses short age labels ("1 a 4", "80 ou mais",
# "<1") that the frozen recipe does not map (it expects "1 a 4 anos", ..., "80 anos ou mais").
_LEGACY_AGE_MAP = {
    "<1": "Menos de 1 ano",
    "1 a 4": "1 a 4 anos",
    "5 a 9": "5 a 9 anos",
    "10 a 14": "10 a 14 anos",
    "15 a 19": "15 a 19 anos",
    "20 a 29": "20 a 29 anos",
    "30 a 39": "30 a 39 anos",
    "40 a 49": "40 a 49 anos",
    "50 a 59": "50 a 59 anos",
    "60 a 69": "60 a 69 anos",
    "70 a 79": "70 a 79 anos",
    "80 ou mais": "80 anos ou mais",
}


def _pad_legacy_cons(sandbox: Path) -> None:
    """Normalise legacy CONS files in the sandbox so the frozen recipe runs unchanged for old years."""
    import glob

    for path in glob.glob(str(Path(sandbox) / "tiss" / "ambulatorial" / "extracted" / "*_CONS" / "*.csv")):
        with open(path, encoding="utf-8-sig") as handle:
            header = handle.readline().rstrip("\n").split(";")
        add_regime = "REGIME_ATENDIMENTO" not in header
        age_index = header.index("FAIXA_ETARIA") if "FAIXA_ETARIA" in header else None
        if not add_regime and age_index is None:
            continue
        out_header = header + (["REGIME_ATENDIMENTO"] if add_regime else [])
        lines = [";".join(out_header)]
        with open(path, encoding="utf-8-sig") as handle:
            handle.readline()
            for line in handle:
                parts = line.rstrip("\n").split(";")
                if age_index is not None and age_index < len(parts):
                    # TISS fields may be quoted; compare on the unquoted value.
                    value = parts[age_index].strip().strip('"')
                    if value in _LEGACY_AGE_MAP:
                        parts[age_index] = _LEGACY_AGE_MAP[value]
                    elif "identificado" in value:
                        parts[age_index] = "Nao identificado"
                if add_regime:
                    parts.append("")
                lines.append(";".join(parts))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


def _install_legacy_shim() -> None:
    """Wrap the frozen recipe's `prepare_sandbox` to normalise legacy CONS files."""
    original = b2.prepare_sandbox

    def prepare_sandbox(repo, panel_dir, month, sandbox):
        original(repo, panel_dir, month, sandbox)
        _pad_legacy_cons(sandbox)

    b2.prepare_sandbox = prepare_sandbox


def configure(years):
    """Point both builders at the multi-year raw and interim trees."""
    years = sorted(years)
    lo, hi = years[0], years[-1]
    months = panel_months(years)
    raw_rel = Path(f"data/raw/ans/panel_{lo}_{hi}")
    out_rel = Path(f"data/interim/panel_{lo}_{hi}")
    completeness = f"panel_{lo}_{hi}_completeness.json"
    # part 1 globals
    p1.MONTHS = months
    p1.PANEL_DIR_REL = raw_rel
    p1.COMPLETENESS_JSON = completeness
    p1.COMPLETENESS_MD = completeness.replace(".json", ".md")
    # part 2 globals
    b2.MONTHS = months
    b2.PANEL_DIR_REL = raw_rel
    b2.OUT_DIR_REL = out_rel
    b2.COMPLETENESS_REL = raw_rel / p1.STATUS_DIRNAME / completeness
    b2.STACKED_NAME = f"modeling_panel_v2_{lo}_{hi}.csv"
    b2.MANIFEST_REL = Path("assets") / "modeling" / "manifests" / f"panel_{lo}_{hi}_manifest.json"
    # disable the July-2025 parity snapshot for a build that does not include July 2025
    b2.JULY = "000000" if "202507" not in months else "202507"
    return months, raw_rel, out_rel


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--years", default="2024", help="comma-separated years, e.g. 2023,2024")
    parser.add_argument("--repo", type=Path, default=SCRIPTS.parent)
    parser.add_argument("--months", default=None, help="override the month list (subset)")
    parser.add_argument(
        "--legacy-cons-shim",
        dest="legacy_cons_shim",
        action="store_true",
        default=True,
        help="normalise pre-2023 CONS files (REGIME_ATENDIMENTO, short age labels) so the recipe runs",
    )
    parser.add_argument(
        "--no-legacy-cons-shim", dest="legacy_cons_shim", action="store_false"
    )
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        return 0

    years = [int(y) for y in args.years.split(",") if y.strip()]
    months, raw_rel, out_rel = configure(years)
    if args.legacy_cons_shim:
        _install_legacy_shim()
    selected = [m.strip() for m in args.months.split(",")] if args.months else months
    print(f"[multi-v2] years={years} months={len(selected)} raw={raw_rel} out={out_rel}")
    return b2.main(["--repo", str(args.repo), "--months", ",".join(selected)])


def _selfcheck() -> None:
    months, raw_rel, out_rel = configure([2023, 2024])
    assert months[0] == "202301" and months[-1] == "202412" and len(months) == 24
    assert raw_rel.as_posix() == "data/raw/ans/panel_2023_2024"
    assert out_rel.as_posix() == "data/interim/panel_2023_2024"
    assert b2.MONTHS == months and b2.JULY == "000000"
    assert b2.STACKED_NAME == "modeling_panel_v2_2023_2024.csv"
    print("multi-year V2 build self-check OK")


if __name__ == "__main__":
    raise SystemExit(main())
