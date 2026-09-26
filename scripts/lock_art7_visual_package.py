#!/usr/bin/env python3
"""Refresh the hashes in the Artifact 7 visual evidence manifest.

Run after the final notebook run, on the files that run produced. It keeps the manifest's figure
and source list as it is and only rewrites the SHA-256 values, using the same hash the QA harness
checks (`content_sha256`: LF-normalized for text sources, raw bytes for figures), so the lock
holds on every operating system. It fails if a listed figure or source does not exist.

Usage
    pixi run python scripts/lock_art7_visual_package.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "qa"))
from artifact7_qa import content_sha256  # noqa: E402

MANIFEST = REPO / "assets" / "model_comparison" / "visual_manifest_202507.json"


def main() -> int:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    missing = []
    for record in payload["records"]:
        figure = REPO / record["figure"]
        if not figure.exists():
            missing.append(record["figure"])
            continue
        record["sha256"] = content_sha256(figure)
        for source in record.get("sources", []):
            path = REPO / source["path"]
            if not path.exists():
                missing.append(source["path"])
                continue
            source["sha256"] = content_sha256(path)
    if missing:
        print("[FAIL] listed files not found: " + ", ".join(missing), file=sys.stderr)
        return 1
    payload["hash_contract"] = "sha256; text sources normalized to LF line endings, figures as raw bytes"
    MANIFEST.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[PASS] refreshed {len(payload['records'])} figure records in {MANIFEST.relative_to(REPO).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
