#!/usr/bin/env python3
"""Fetch the ANS Caderno de Informacao editions the Artifact 8 QA harness reads.

The harness cross-validates the project's July census against an external
authoritative source. That source is a published workbook, not project data, so
it is downloaded on demand rather than committed: `data/` is git-ignored under
the project's data-protection commitment, and these files are 2 MB of binary
each.

Usage
    pixi run download-ans-caderno
    python scripts/download_ans_caderno.py --dest data/raw/ans/caderno
    python scripts/download_ans_caderno.py --force      # re-fetch even if present

Existing files are left alone unless --force is passed, matching the other
downloaders in this folder. ANS republishes editions in place, so --force is
the way to pick up a correction.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "qa"))
import qa8_config as cfg  # noqa: E402

USER_AGENT = "Inteli-G03-reproducibility/1.0"
# A Caderno edition is a couple of megabytes; anything far below that is an
# error page rather than a workbook.
MIN_PLAUSIBLE_BYTES = 500_000
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def download(url: str, destination: Path, retries: int = 3) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    tmp.unlink(missing_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        print(f"[download {attempt}/{retries}] {url}")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=180) as response, tmp.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            size = tmp.stat().st_size
            if size < MIN_PLAUSIBLE_BYTES:
                raise IOError(f"downloaded only {size:,} bytes, which is not a workbook")
            with tmp.open("rb") as handle:
                if handle.read(8) != OLE_SIGNATURE:
                    raise IOError("downloaded file is not an Excel 97-2003 workbook")
            tmp.replace(destination)
            print(f"[ok]       {destination} ({size:,} bytes)")
            return
        except Exception as exc:  # noqa: BLE001 - network, HTTP and IO all retry
            last_error = exc
            tmp.unlink(missing_ok=True)
            print(f"[retry]    {exc}")
            if attempt < retries:
                time.sleep(2 * attempt)
    raise SystemExit(f"could not download {url}: {last_error}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dest", default=cfg.CADERNO_DIR,
                        help=f"where to write the editions (default {cfg.CADERNO_DIR})")
    parser.add_argument("--force", action="store_true",
                        help="download again even when the file is already present")
    args = parser.parse_args()

    dest = Path(args.dest)
    for filename, competency in sorted(cfg.CADERNO_EDITIONS.items()):
        target = dest / filename
        if target.exists() and not args.force:
            print(f"[skip]     {target} already present (reporting {competency})")
            continue
        download(f"{cfg.CADERNO_SOURCE_URL}/{filename}", target)

    print()
    print(f"Ready. Run: pixi run python src/qa/artifact8_qa.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
