#!/usr/bin/env python3
"""Multi-year ANS panel download (fork A of the temporal extension).

The 2025 panel builder (`build_monthly_panel_2025.py`) hardcodes 2025; this wrapper reuses its
robust validation/download machinery (`ensure_source`, `summarize`, `write_summary`, `extract_all`)
for an arbitrary range of years, so a longer history can be fetched for the temporal study. The ANS
FTP serves TISS and the ICB census back to 2015.

    python scripts/build_multi_year_panel.py --years 2024          # fetch 2024 only
    python scripts/build_multi_year_panel.py --years 2023,2024,2025
    python scripts/build_multi_year_panel.py --years 2024 --no-download   # validate only
    python scripts/build_multi_year_panel.py --selfcheck           # data-free URL check

No data is read by `--selfcheck`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_monthly_panel_2025 as bmp  # noqa: E402


def panel_months(years) -> list[str]:
    return [f"{year}{month:02d}" for year in years for month in range(1, 13)]


def tiss_url(state: str, month: str, mode_label: str, mode_code: str, kind: str) -> str:
    stem = f"{state}_{month}_{mode_code}_{kind}"
    return f"{bmp.TISS_BASE}/{mode_label}/{month[:4]}/{state}/{stem}.zip"


def census_url(state: str, month: str) -> str:
    stem = f"pda-024-icb-{state}-{month[:4]}_{month[4:]}"
    return f"{bmp.CENSUS_BASE}/{month}/{stem}.zip"


def expected_sources(state: str, month: str) -> list[bmp.SourceFile]:
    """The five archives a (state, month) cell needs, with the year taken from the month."""
    sources: list[bmp.SourceFile] = []
    for mode_label, mode_code in bmp.TISS_MODES:
        for kind in bmp.TISS_KINDS:
            stem = f"{state}_{month}_{mode_code}_{kind}"
            sources.append(
                bmp.SourceFile(
                    kind="tiss",
                    state=state,
                    month=month,
                    url=tiss_url(state, month, mode_label, mode_code, kind),
                    zip_rel=f"raw/tiss/{mode_label.lower()}/{state}/{stem}.zip",
                    member_name=f"{stem}.csv",
                )
            )
    census_stem = f"pda-024-icb-{state}-{month[:4]}_{month[4:]}"
    sources.append(
        bmp.SourceFile(
            kind="census",
            state=state,
            month=month,
            url=census_url(state, month),
            zip_rel=f"raw/beneficiarios/{month}/{census_stem}.zip",
            member_name=f"{census_stem}.csv",
        )
    )
    return sources


def _configure(years) -> tuple[list[str], Path]:
    months = panel_months(years)
    panel_dir = Path(f"data/raw/ans/panel_{min(years)}_{max(years)}")
    bmp.MONTHS = months
    bmp.PANEL_DIR_REL = panel_dir
    bmp.COMPLETENESS_JSON = f"panel_{min(years)}_{max(years)}_completeness.json"
    bmp.COMPLETENESS_MD = f"panel_{min(years)}_{max(years)}_completeness.md"
    bmp.expected_sources = expected_sources
    return months, panel_dir


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--years", default="2025", help="comma-separated years, e.g. 2024 or 2023,2024,2025")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--dest", default=None)
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--extract", action="store_true")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        return 0

    years = [int(y) for y in args.years.split(",") if y.strip()]
    months, panel_dir_rel = _configure(years)
    repo = Path(args.repo).resolve()
    panel_dir = Path(args.dest).resolve() if args.dest else (repo / panel_dir_rel)
    panel_dir.mkdir(parents=True, exist_ok=True)

    print(f"[multi] years={years} states={len(bmp.STATES)} months={len(months)} -> {panel_dir}")
    results = []
    for month in months:
        for state in bmp.STATES:
            results.extend(
                bmp.ensure_source(source, panel_dir=panel_dir, download=not args.no_download, force=args.force)
                for source in expected_sources(state, month)
            )
    summary = bmp.summarize(results)
    bmp.print_summary(summary)
    bmp.write_summary(summary, panel_dir / bmp.STATUS_DIRNAME)
    if args.extract:
        bmp.extract_all(results, panel_dir)
    return 0 if summary["overall_complete"] else 1


def _selfcheck() -> None:
    months = panel_months([2023, 2024])
    assert months[0] == "202301" and months[-1] == "202412" and len(months) == 24
    # 2024 URLs are year-correct and match the verified ANS layout
    assert tiss_url("AC", "202401", "AMBULATORIAL", "AMB", "DET").endswith(
        "/TISS/AMBULATORIAL/2024/AC/AC_202401_AMB_DET.zip"
    )
    assert census_url("AC", "202401").endswith(
        "/informacoes_consolidadas_de_beneficiarios-024/202401/pda-024-icb-AC-2024_01.zip"
    )
    sources = expected_sources("AC", "202401")
    assert len(sources) == 5
    assert all(source.url.endswith((".zip",)) for source in sources)
    assert sources[0].zip_rel.startswith("raw/tiss/")
    print("multi-year panel self-check OK")


if __name__ == "__main__":
    raise SystemExit(main())
