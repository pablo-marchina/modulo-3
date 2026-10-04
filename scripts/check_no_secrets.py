#!/usr/bin/env python3
"""Fail when a tracked file contains a database URL with credentials or a live API key.

The dashboard backend reads its Neon connection string and its write API key from the
git-ignored `.env` (locally) and Vercel's environment settings (deployed); neither may ever be
committed. This check needs only the standard library and git, and runs in CI on every push and
merge request.

Usage
    python scripts/check_no_secrets.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MAX_BYTES = 5_000_000

CREDENTIAL_URL = re.compile(
    r"postgres(?:ql)?(?:\+[a-z0-9_]+)?://[^\s:@/]+:[^\s:@/]+@", re.IGNORECASE
)
ENV_ASSIGNMENT = re.compile(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=\s*(.+)$")
SECRET_NAME = re.compile(r"(_API_KEY|_SECRET|_TOKEN|_PASSWORD)$")
PLACEHOLDER_CREDENTIALS = ("user:password", "user:pass", "user:secret", "user:changeme")
PLACEHOLDER_VALUES = {"", '""', "''", "changeme", "your-api-key", "your_api_key"}


def _credential_hits(text: str) -> list[int]:
    hits = []
    for match in CREDENTIAL_URL.finditer(text):
        credential = match.group(0).rsplit("@", 1)[0].rsplit("//", 1)[-1]
        if credential.lower() in PLACEHOLDER_CREDENTIALS:
            continue
        hits.append(text.count("\n", 0, match.start()) + 1)
    return hits


def _api_key_hits(text: str) -> list[int]:
    hits = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = ENV_ASSIGNMENT.match(stripped)
        if not match:
            continue
        name, value = match.group(1), match.group(2).strip()
        if not SECRET_NAME.search(name):
            continue
        if value in PLACEHOLDER_VALUES or value.startswith("$"):
            continue
        hits.append(line_number)
    return hits


def main() -> int:
    tracked = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True
    ).stdout.decode().split("\0")
    hits = []
    for rel in filter(None, tracked):
        path = REPO / rel
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line in _credential_hits(text) + _api_key_hits(text):
            hits.append(f"{rel}:{line}")
    if hits:
        print("Secrets are tracked; move them into the git-ignored .env:")
        for hit in sorted(set(hits)):
            print(f"  {hit}")
        return 1
    print(f"No database credentials or API keys in {len([t for t in tracked if t])} tracked files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
