"""Resolution of the frozen ART-7 inputs the dashboard depends on.

At runtime the backend prefers a live results directory (the repository's `assets/`
tree, or whatever `ART7_RESULTS_DIR` points at). When that directory is absent — for
example in a deployment that ships only `dashboard/` — it falls back to the committed
bundle under `app/data/`, produced by `dashboard/backend/scripts/bundle_art7_inputs.py`.
"""

from pathlib import Path

from .config import get_settings

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RESULTS_DIR = REPO_ROOT / "assets" / "model_comparison" / "results"

DEV_COMPARISON_NAME = "unified_development_model_comparison_202507.json"
HOLDOUT_LOCK_NAME = "sealed_holdout_lock_202507.json"
RELEASE_MANIFEST_NAME = "art7_release_manifest_202507.json"

DATA_DIR = Path(__file__).with_name("data")
BUNDLED_MODEL_CARDS = DATA_DIR / "model_cards_202507.json"
BUNDLED_GATE_SNAPSHOT = DATA_DIR / "art7_gate_snapshot_202507.json"


def results_dir() -> Path:
    configured = get_settings().art7_results_dir
    return Path(configured) if configured else DEFAULT_RESULTS_DIR


def results_dir_available() -> bool:
    directory = results_dir()
    return (directory / DEV_COMPARISON_NAME).exists() and (directory / HOLDOUT_LOCK_NAME).exists()


def release_manifest_path() -> Path:
    return results_dir() / RELEASE_MANIFEST_NAME


def dev_comparison_path() -> Path:
    return results_dir() / DEV_COMPARISON_NAME


def holdout_lock_path() -> Path:
    return results_dir() / HOLDOUT_LOCK_NAME
