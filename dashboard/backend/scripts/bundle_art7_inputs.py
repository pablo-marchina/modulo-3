#!/usr/bin/env python3
"""Freeze the ART-7 inputs the backend needs into committed files under `app/data/`.

Run from the repository root:

    pixi run -e dashboard dashboard-bundle-art7

The bundle lets a deployment that ships only `dashboard/` evaluate the release gate and
seed the model cards without the repository's `assets/` tree. The live path still wins
whenever the results directory is present.
"""

import json

from app import art7


def _manifest_metadata() -> dict:
    manifest_path = art7.release_manifest_path()
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    run = manifest.get("run") or {}
    git = manifest.get("git") or {}
    return {
        "reference_month": manifest.get("reference_month"),
        "git_commit": git.get("commit") or run.get("git_commit") or run.get("commit"),
        "frozen_at_utc": run.get("frozen_at_utc"),
    }


def main() -> None:
    if not art7.results_dir_available():
        raise SystemExit(f"ART-7 results not found at {art7.results_dir()}")

    from app.gates import evaluate_release_gate
    from app.seed import load_model_cards_live

    art7.DATA_DIR.mkdir(parents=True, exist_ok=True)

    cards = load_model_cards_live()
    art7.BUNDLED_MODEL_CARDS.write_text(json.dumps(cards, indent=2) + "\n", encoding="utf-8")

    status = evaluate_release_gate()
    snapshot = {
        "artifact": "art7_gate_snapshot",
        "open": status.open,
        "reason": status.reason,
        **_manifest_metadata(),
    }
    art7.BUNDLED_GATE_SNAPSHOT.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")

    print(f"wrote {art7.BUNDLED_MODEL_CARDS}")
    print(f"wrote {art7.BUNDLED_GATE_SNAPSHOT}")


if __name__ == "__main__":
    main()
