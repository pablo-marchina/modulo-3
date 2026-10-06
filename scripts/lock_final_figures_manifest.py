#!/usr/bin/env python3
"""Refresh the hashes in the final-report figures manifest (#182).

Run after `pixi run build-final-figures`, on the files that run produced. It keeps the
manifest's record list, captions and scope as they are and only rewrites the SHA-256 values,
using the same hash the Artifact 7 QA harness checks (`content_sha256`: LF-normalized for text
sources, raw bytes for figures), so the lock holds on every operating system. It fails if a
listed figure or source does not exist.

Usage
    pixi run python scripts/lock_final_figures_manifest.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.reporting.final_figures.manifest import (  # noqa: E402
    HASH_CONTRACT,
    content_sha256,
    manifest_path,
    write_manifest,
)


def main() -> int:
    path = manifest_path(REPO)
    payload = json.loads(path.read_text(encoding="utf-8"))
    missing = []
    for record in payload["records"]:
        figure = REPO / record["figure"]
        if not figure.exists():
            missing.append(record["figure"])
            continue
        record["sha256"] = content_sha256(figure)
        for source in record.get("sources", []):
            source_path = REPO / source["path"]
            if not source_path.exists():
                missing.append(source["path"])
                continue
            source["sha256"] = content_sha256(source_path)
    if missing:
        print("[FAIL] listed files not found: " + ", ".join(missing), file=sys.stderr)
        return 1
    payload["hash_contract"] = HASH_CONTRACT
    write_manifest(payload, REPO)
    print(
        f"[PASS] refreshed {len(payload['records'])} figure records in "
        f"{path.relative_to(REPO).as_posix()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
