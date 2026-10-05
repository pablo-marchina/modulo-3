#!/usr/bin/env python3
"""Fail when a tracked file contains a Google Drive or Docs identifier.

The partner's confidential export is reached through a Drive folder shared with Inteli accounts
only, so access is granted per Google account and there is no link to commit: notebook 1 reads
the folder in place on Colab and a manually downloaded zip locally. This check keeps any Drive or
Docs link with a path out of version control, so an anonymous link cannot be reintroduced as a
shortcut around that. It uses the same pattern as the QA harness (`src/qa/qa_config.py`), needs
only the standard library and git, and runs in CI on every push and merge request.

Usage
    python scripts/check_private_links.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src" / "qa"))
from qa_config import PRIVATE_URL_PATTERNS  # noqa: E402

MAX_BYTES = 5_000_000


def main() -> int:
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True
    ).stdout.decode().split("\0")
    patterns = [re.compile(p) for p in PRIVATE_URL_PATTERNS]
    hits = []
    for rel in filter(None, tracked):
        path = REPO / rel
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                hits.append(f"{rel}:{line}")
    if hits:
        print("Google Drive or Docs identifiers are tracked; move them into the git-ignored .env:")
        for hit in sorted(set(hits)):
            print(f"  {hit}")
        return 1
    print(f"No Drive or Docs identifiers in {len([t for t in tracked if t])} tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
