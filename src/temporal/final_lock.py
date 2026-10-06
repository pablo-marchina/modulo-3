#!/usr/bin/env python3
"""Lock the clean final slice before it is scored (mode-B substitution).

Hashes the panel rows of the final months, writes a lock file with the sha256 and the months, and
appends an entry to an access log. The final is scored exactly once, afterwards, by the pre-registered
evaluation. Nothing here scores the model.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal.panel import load_panel  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCK_REL = Path("assets") / "temporal" / "temporal_final_lock.json"
LOG_REL = Path("outputs") / "temporal" / "final_access_log.txt"


def final_hash(panel: pd.DataFrame, months) -> str:
    subset = panel[panel["reference_month"].isin(list(months))]
    columns = sorted(subset.columns)
    ordered = subset.sort_values(["reference_month", *[c for c in columns if c != "reference_month"]])[columns]
    return hashlib.sha256(ordered.to_csv(index=False).encode("utf-8")).hexdigest()


def lock(panel: pd.DataFrame, months, repo=REPO_ROOT) -> Path:
    months = sorted(months)
    digest = final_hash(panel, months)
    payload = {
        "months": months,
        "n_rows": int(panel["reference_month"].isin(months).sum()),
        "sha256": digest,
        "locked_at": datetime.now(timezone.utc).isoformat(),
    }
    lock_path = Path(repo) / LOCK_REL
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    log_path = Path(repo) / LOG_REL
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"{payload['locked_at']} lock months={','.join(months)} sha256={digest}\n")
    return lock_path


def _selfcheck() -> None:
    import tempfile

    panel = pd.DataFrame(
        [
            {"reference_month": f"{y}{m:02d}", "category": "breast_imaging", "claim_count": 1}
            for y in (2026,) for m in range(1, 4)
        ]
    )
    with tempfile.TemporaryDirectory() as tmp:
        path = lock(panel, ("202601", "202602"), repo=tmp)
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        assert payload["months"] == ["202601", "202602"]
        assert len(payload["sha256"]) == 64
        assert (Path(tmp) / LOG_REL).read_text(encoding="utf-8").count("lock months") == 1
    print("final_lock self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Lock the clean final slice.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--panel", type=Path, default=None)
    parser.add_argument("--years", default="2026", help="comma-separated final years")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0
    years = [y.strip() for y in args.years.split(",") if y.strip()]
    panel = load_panel(repo=args.repo, path=args.panel)
    months = [m for m in sorted(panel["reference_month"].unique()) if m[:4] in years]
    if not months:
        raise SystemExit(f"no months for years {years} in {args.panel or 'default panel'}")
    path = lock(panel, months, repo=args.repo)
    print(f"[final-lock] {len(months)} months locked -> {path}")
    return 0


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
