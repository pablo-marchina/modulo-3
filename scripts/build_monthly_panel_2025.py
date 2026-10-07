#!/usr/bin/env python3
"""Build the 2025 monthly panel sources for Artifact 8 (#204).

The panel is the raw ANS feedstock for the 2025 monthly modeling grid: for each of
seven North-region states and each month of 2025 it needs four TISS submissions
(AMBULATORIAL/HOSPITALAR x CONS/DET) plus that month's beneficiary census. That is
7 states x 12 months x 5 files = 420 archives (~967 MiB compressed).

Only the raw zips are canonical. They are written under the Git-ignored tree
`data/raw/ans/panel_2025/` and are never extracted unless `--extract` is passed.
The July locked inputs used by Artifact 7 live elsewhere under `data/raw/ans/`;
every write is kept inside the resolved panel directory, so those locked paths
are never touched. The default directory is `data/raw/ans/panel_2025/`; passing
`--dest` may redirect the whole panel elsewhere (e.g. a sandbox), in which case
nothing under `data/raw/ans/` is written at all.

Usage
    pixi run build-panel-2025                 # download + validate the full panel
    pixi run build-panel-2025-cached          # validate the existing panel, no network
    python scripts/build_monthly_panel_2025.py --dest /tmp/panel --no-download
    python scripts/build_monthly_panel_2025.py --extract   # also write CSVs

Exit code is 0 only when all 420 archives are present and valid; 2 when any month
is blocked. A single failed file is recorded and never aborts the run. The
completeness report is written under `panel_2025/_status/` as a stable JSON
contract plus a sibling Markdown matrix for humans.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

USER_AGENT = "Inteli-G03-reproducibility/1.0"

STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
MONTHS = [f"2025{month:02d}" for month in range(1, 13)]
TISS_MODES = [("AMBULATORIAL", "AMB"), ("HOSPITALAR", "HOSP")]
TISS_KINDS = ["CONS", "DET"]

TISS_BASE = "https://dadosabertos.ans.gov.br/FTP/PDA/TISS"
CENSUS_BASE = (
    "https://dadosabertos.ans.gov.br/FTP/PDA/"
    "informacoes_consolidadas_de_beneficiarios-024"
)

PANEL_DIR_REL = Path("data/raw/ans/panel_2025")
STATUS_DIRNAME = "_status"
EXTRACT_DIRNAME = "extracted"
COMPLETENESS_JSON = "panel_2025_completeness.json"
COMPLETENESS_MD = "panel_2025_completeness.md"

# ANS serves a small HTML error page for a missing competency, so a present file
# below this size is a failed fetch, not data. Real archives are hundreds of KiB.
MIN_PLAUSIBLE_BYTES = 1024
# PA and AM monthly archives reach tens of MiB; give the socket room to finish.
URL_TIMEOUT_SECONDS = 300


@dataclass(frozen=True)
class SourceFile:
    """One expected archive: canonical location, URL, and the CSV member it holds.

    `kind` is the source family ("tiss" or "census"); the TISS variant is encoded
    in `member_name` and `zip_rel`.
    """

    kind: str
    state: str
    month: str
    url: str
    zip_rel: str
    member_name: str


@dataclass
class FileResult:
    """Outcome of ensuring one source is present and valid."""

    state: str
    month: str
    kind: str
    url: str
    zip_rel: str
    member_name: str
    size: int
    sha256: str
    ok: bool
    reason: str

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "month": self.month,
            "kind": self.kind,
            "url": self.url,
            "zip_rel": self.zip_rel,
            "member_name": self.member_name,
            "size": self.size,
            "sha256": self.sha256,
            "ok": self.ok,
            "reason": self.reason,
        }


def expected_sources(state: str, month: str) -> list[SourceFile]:
    """Return the five archives a (state, month) cell needs, in a fixed order."""
    iso = f"{month[:4]}_{month[4:]}"
    sources: list[SourceFile] = []
    for mode_label, mode_code in TISS_MODES:
        for kind in TISS_KINDS:
            stem = f"{state}_{month}_{mode_code}_{kind}"
            sources.append(
                SourceFile(
                    kind="tiss",
                    state=state,
                    month=month,
                    url=f"{TISS_BASE}/{mode_label}/2025/{state}/{stem}.zip",
                    zip_rel=f"raw/tiss/{mode_label.lower()}/{state}/{stem}.zip",
                    member_name=f"{stem}.csv",
                )
            )
    census_stem = f"pda-024-icb-{state}-{iso}"
    sources.append(
        SourceFile(
            kind="census",
            state=state,
            month=month,
            url=f"{CENSUS_BASE}/{month}/{census_stem}.zip",
            zip_rel=f"raw/beneficiarios/{month}/{census_stem}.zip",
            member_name=f"{census_stem}.csv",
        )
    )
    return sources


def month_blocked(file_results) -> bool:
    """A cell or month is blocked when any of the files it covers is not ok."""
    return any(not result.ok for result in file_results)


def validate_zip(path: Path, member_name: str) -> tuple[bool, str]:
    """Structurally validate an archive and its expected member.

    Reasons: missing, empty, bad_zip, crc_fail, member_missing, member_empty, ok.
    A zero-byte or implausibly small file is reported as "empty" because ANS serves
    a tiny error page when a competency's URL is wrong.
    """
    if not path.exists():
        return False, "missing"
    if path.stat().st_size < MIN_PLAUSIBLE_BYTES:
        return False, "empty"
    try:
        with zipfile.ZipFile(path) as archive:
            bad_member = archive.testzip()
            if bad_member is not None:
                return False, "crc_fail"
            if member_name not in archive.namelist():
                return False, "member_missing"
            if archive.getinfo(member_name).file_size == 0:
                return False, "member_empty"
    except zipfile.BadZipFile:
        return False, "bad_zip"
    return True, "ok"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, destination: Path, retries: int = 3) -> None:
    """Download atomically via a `.part` file, retrying network/HTTP/IO failures."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    tmp.unlink(missing_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        print(f"[download {attempt}/{retries}] {url}")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with (
                urllib.request.urlopen(
                    request, timeout=URL_TIMEOUT_SECONDS
                ) as response,
                tmp.open("wb") as handle,
            ):
                shutil.copyfileobj(response, handle)
            if tmp.stat().st_size == 0:
                raise IOError("downloaded file is empty")
            tmp.replace(destination)
            return
        except Exception as exc:  # noqa: BLE001 - network/HTTP/IO all retry
            last_error = exc
            tmp.unlink(missing_ok=True)
            print(f"[retry]    {exc}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Could not download {url}: {last_error}") from last_error


def _guard_within(target: Path, root: Path) -> None:
    """Structural guarantee that no write leaves the panel root."""
    if not target.resolve().is_relative_to(root.resolve()):
        raise RuntimeError(f"Refusing to write outside panel dir: {target.resolve()}")


def _result(source: SourceFile, target: Path, ok: bool, reason: str) -> FileResult:
    present = target.exists()
    return FileResult(
        state=source.state,
        month=source.month,
        kind=source.kind,
        url=source.url,
        zip_rel=source.zip_rel,
        member_name=source.member_name,
        size=target.stat().st_size if present else 0,
        sha256=_sha256(target) if present else "",
        ok=ok,
        reason=reason,
    )


def ensure_source(
    source: SourceFile, *, panel_dir: Path, download: bool, force: bool
) -> FileResult:
    """Ensure one archive is present and valid, downloading only when allowed.

    Present and valid: validated in place (skip + revalidate). Present but invalid
    and downloads allowed: re-fetched once and revalidated. Absent and downloads
    disallowed: reported missing. Any per-file failure is recorded, not raised.
    """
    target = panel_dir / source.zip_rel
    _guard_within(target, panel_dir)

    if target.exists() and not force:
        ok, reason = validate_zip(target, source.member_name)
        if ok:
            print(f"[skip]     {source.zip_rel} (validated)")
            return _result(source, target, True, "ok")
        print(f"[recheck]  {source.zip_rel}: {reason}")
        if not download:
            return _result(source, target, False, reason)
        print(f"[refetch]  {source.zip_rel} (was {reason})")
    elif not target.exists() and not download:
        return _result(source, target, False, "missing")

    try:
        _download(source.url, target)
    except Exception as exc:  # noqa: BLE001 - one file must never abort the run
        print(f"[block]    {source.zip_rel}: {exc}")
        return _result(source, target, False, "download_failed")

    ok, reason = validate_zip(target, source.member_name)
    print(f"[{'ok' if ok else 'block'}]    {source.zip_rel} ({reason})")
    return _result(source, target, ok, reason)


def process(
    state: str, month: str, *, panel_dir: Path, download: bool, force: bool
) -> list[FileResult]:
    return [
        ensure_source(source, panel_dir=panel_dir, download=download, force=force)
        for source in expected_sources(state, month)
    ]


def summarize(results: list[FileResult]) -> dict:
    """Build the stable completeness contract consumed by part 2."""
    cells = {state: {month: "BLOCK" for month in MONTHS} for state in STATES}
    grouped: dict[tuple[str, str], list[FileResult]] = {}
    for result in results:
        grouped.setdefault((result.state, result.month), []).append(result)
    for (state, month), group in grouped.items():
        if state in cells and month in cells[state]:
            cells[state][month] = "BLOCK" if month_blocked(group) else "ok"

    files = [result.to_dict() for result in results]
    states_detail = {}
    for state in STATES:
        complete = sum(1 for month in MONTHS if cells[state][month] == "ok")
        states_detail[state] = {
            "months_ok": complete,
            "months_blocked": len(MONTHS) - complete,
        }
    months_detail = {}
    for month in MONTHS:
        complete = sum(1 for state in STATES if cells[state][month] == "ok")
        months_detail[month] = {
            "states_ok": complete,
            "states_blocked": len(STATES) - complete,
        }

    expected_files = len(STATES) * len(MONTHS) * 5
    overall_complete = len(results) == expected_files and all(
        result.ok for result in results
    )

    return {
        "panel": "2025",
        "states": STATES,
        "months": MONTHS,
        "expected_files": expected_files,
        "cells": cells,
        "states_detail": states_detail,
        "months_detail": months_detail,
        "files": files,
        "totals": {
            "files": len(files),
            "files_ok": sum(1 for result in results if result.ok),
            "files_blocked": sum(1 for result in results if not result.ok),
            "cells_ok": sum(
                1 for state in STATES for month in MONTHS if cells[state][month] == "ok"
            ),
            "cells_blocked": sum(
                1
                for state in STATES
                for month in MONTHS
                if cells[state][month] == "BLOCK"
            ),
            "months_ok": sum(
                1 for month in MONTHS if months_detail[month]["states_blocked"] == 0
            ),
            "months_blocked": sum(
                1 for month in MONTHS if months_detail[month]["states_blocked"] > 0
            ),
        },
        "overall_complete": overall_complete,
    }


def print_summary(summary: dict) -> None:
    """Console 12x7 matrix plus per-state and per-month completeness rows."""
    cells = summary["cells"]
    print()
    print("2025 monthly panel completeness (rows=states, cols=months)")
    header = "state  " + "".join(month.rjust(7) for month in MONTHS) + "   months"
    print(header)
    for state in STATES:
        row = state.ljust(7)
        complete = 0
        for month in MONTHS:
            status = cells[state][month]
            row += status.rjust(7)
            complete += status == "ok"
        print(f"{row}   {complete}/{len(MONTHS)}")

    month_row = "states "
    for month in MONTHS:
        status = summary["months_detail"][month]
        month_row += f"{status['states_ok']}/{len(STATES)}".rjust(7)
    print(month_row)

    blocked = [entry for entry in summary["files"] if not entry["ok"]]
    print()
    if blocked:
        print(f"Blocked files ({len(blocked)}):")
        for entry in blocked:
            print(f"  {entry['zip_rel']}  ({entry['reason']})")
    else:
        print("No blocked files.")
    overall = "COMPLETE" if summary["overall_complete"] else "INCOMPLETE"
    print(
        f"Overall: {overall} ({summary['totals']['files_ok']}/{summary['expected_files']} files ok)"
    )


def render_markdown(summary: dict) -> str:
    cells = summary["cells"]
    lines = [
        "# 2025 monthly panel completeness",
        "",
        f"Expected archives: {summary['expected_files']} "
        f"(7 states x 12 months x 5 sources).",
        "",
        "| state | " + " | ".join(MONTHS) + " | months ok |",
        "| --- | " + " | ".join("---" for _ in MONTHS) + " | --- |",
    ]
    for state in STATES:
        detail = summary["states_detail"][state]
        row = " | ".join(
            "ok" if cells[state][month] == "ok" else "BLOCK" for month in MONTHS
        )
        lines.append(f"| {state} | {row} | {detail['months_ok']}/{len(MONTHS)} |")

    blocked = [entry for entry in summary["files"] if not entry["ok"]]
    lines += ["", f"## Blocked files ({len(blocked)})", ""]
    if blocked:
        for entry in blocked:
            lines.append(f"- `{entry['zip_rel']}` ({entry['reason']})")
    else:
        lines.append("None.")
    overall = "COMPLETE" if summary["overall_complete"] else "INCOMPLETE"
    lines += ["", f"Overall: **{overall}**.", ""]
    return "\n".join(lines)


def write_summary(summary: dict, status_dir: Path) -> None:
    status_dir.mkdir(parents=True, exist_ok=True)
    json_path = status_dir / COMPLETENESS_JSON
    json_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_path = status_dir / COMPLETENESS_MD
    md_path.write_text(render_markdown(summary), encoding="utf-8")
    print(f"[status]   wrote {json_path}")
    print(f"[status]   wrote {md_path}")


def extract_all(results: list[FileResult], panel_dir: Path) -> None:
    """Write each valid archive's expected CSV under `panel_2025/extracted/`."""
    out_root = panel_dir / EXTRACT_DIRNAME
    written = 0
    for result in results:
        if not result.ok:
            continue
        target = out_root / Path(result.zip_rel).parent / result.member_name
        _guard_within(target, panel_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(panel_dir / result.zip_rel) as archive:
            with (
                archive.open(result.member_name) as source,
                target.open("wb") as handle,
            ):
                shutil.copyfileobj(source, handle)
        written += 1
    print(f"[extract]  wrote {written} csv file(s) under {out_root}")


def resolve_panel_dir(repo: Path, dest_arg: str | None) -> Path:
    """Resolve the destination, guarding the default against leaving the panel tree."""
    if dest_arg is not None:
        return Path(dest_arg).resolve()
    panel_dir = (repo / PANEL_DIR_REL).resolve()
    expected = (repo / "data" / "raw" / "ans" / "panel_2025").resolve()
    if panel_dir != expected:
        raise RuntimeError(
            f"Refusing default panel dir outside {expected}: {panel_dir}"
        )
    return panel_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".", help="repository root (default: cwd)")
    parser.add_argument(
        "--dest",
        default=None,
        help=f"where to write the panel (default {PANEL_DIR_REL.as_posix()})",
    )
    parser.add_argument(
        "--no-download", action="store_true", help="validate only, never fetch"
    )
    parser.add_argument(
        "--force", action="store_true", help="re-download every archive even if present"
    )
    parser.add_argument(
        "--extract",
        action="store_true",
        help="also write extracted CSVs under the panel",
    )
    args = parser.parse_args(argv)

    if args.no_download and args.force:
        parser.error("--no-download and --force are mutually exclusive")

    repo = Path(args.repo).resolve()
    panel_dir = resolve_panel_dir(repo, args.dest)
    download = not args.no_download
    panel_dir.mkdir(parents=True, exist_ok=True)

    results: list[FileResult] = []
    total_cells = len(STATES) * len(MONTHS)
    cell_index = 0
    for state in STATES:
        for month in MONTHS:
            cell_index += 1
            print(f"\n[cell {cell_index}/{total_cells}] {state} {month}")
            results.extend(
                process(
                    state,
                    month,
                    panel_dir=panel_dir,
                    download=download,
                    force=args.force,
                )
            )

    summary = summarize(results)
    print_summary(summary)
    write_summary(summary, panel_dir / STATUS_DIRNAME)
    if args.extract:
        extract_all(results, panel_dir)

    return 0 if summary["overall_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
