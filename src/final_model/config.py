"""Pre-registered configuration of the Artifact 8 final-model test.

Every value the pre-registration (`assets/final_model/preregistration_art8.json`) fixes lives here,
so the pre-registration and the out-of-time script cannot drift apart. The Artifact 7 values are
read from the frozen Artifact 7 files and never rewritten. The few names that are also written here
as constants (metrics, benchmark, seed, the key order of the ART 7 frozen configs) are cross-checked against those files by
`load_frozen_candidates`, which raises if one drifts. Nothing here computes a metric on any month.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# --- Artifact 7 frozen inputs (read-only) ------------------------------------------------------
ART7_RESULTS = Path("assets/model_comparison/results")
DECISION_RULE_PATH = ART7_RESULTS / "decision_rule_preholdout_202507.json"  # frozen_configs, dev metrics
RF_FROZEN_CONFIG_PATH = ART7_RESULTS / "rf_frozen_config.json"  # n_estimators, random_state
SEALED_LOCK_PATH = ART7_RESULTS / "sealed_holdout_lock_202507.json"  # sealed set: 93 municipalities
SPLIT_MANIFEST_PATH = Path("data/interim/municipality_split_manifest_v2_202507.csv")  # git-ignored; same labels for every month

# --- Data scope --------------------------------------------------------------------------------
FIT_MONTH = "202507"  # the July 2025 development municipalities, exactly as in Artifact 7
TEST_MONTHS = ("202508", "202509", "202510", "202511", "202512")  # scored once, pooled and per month
SEASONALITY_MONTHS = tuple(f"2025{m:02d}" for m in range(1, 13))  # descriptive only, never scored
GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
TARGET_COLUMN = "rate_per_1000"
SPLIT_COLUMN = "split"
FEATURE_COLS = [STATE_COLUMN, "category", "age_bucket", "SEXO"]
SERVICES = (
    "breast_imaging",
    "biopsy_diagnostic",
    "radiotherapy",
    "hormonal_targeted_therapy",
    "other_procedural",
)

# --- Metrics -----------------------------------------------------------------------------------
PRIMARY_METRIC = "exposure_weighted_mae"  # decision_rule_preholdout_202507.json: primary_metric
SECONDARY_METRICS = ("event_count_mae", "poisson_deviance")  # decision_rule_preholdout_202507.json: secondary_metrics
RANDOM_STATE = 42  # rf_frozen_config.json: random_state

# --- Candidates --------------------------------------------------------------------------------
BENCHMARK = "stratified_rate_benchmark"  # decision_rule_preholdout_202507.json: benchmark
# decision_rule_preholdout_202507.json: frozen_configs (key order). Used only by the drift check in
# load_frozen_candidates. It is NOT the tie-break order of the decision rule, which is fixed in
# preregistration_art8.json (decision_rule.several_challengers).
ART7_FROZEN_KEY_ORDER = ("poisson_regression", "decision_tree", "random_forest", "hgb_poisson", "gradient_boosting")
# Fixed settings that are not tuned, copied from scripts/evaluate_sealed_holdout_once.py (FACTORIES).
FIXED_SETTINGS = {
    "poisson_regression": {"max_iter": 300},
    "decision_tree": {"random_state": RANDOM_STATE},
    "random_forest": {"n_estimators": 300, "random_state": RANDOM_STATE, "n_jobs": 1},
    "hgb_poisson": {"loss": "poisson", "max_iter": 200, "early_stopping": True, "random_state": RANDOM_STATE},
    "gradient_boosting": {"n_estimators": 200, "random_state": RANDOM_STATE},
}
# The AutoML slot is filled only from this file, as it stands at the end of Day 3.
AUTOML_SEARCH_PATH = Path("assets/final_model/automl_search_202507.json")

PREREGISTRATION_PATH = Path("assets/final_model/preregistration_art8.json")
OUT_OF_TIME_LOCK_PATH = Path("assets/final_model/out_of_time_lock_2025.json")
# Declared before any Aug-Dec month is scored; additive to the pre-registration, which it leaves unchanged.
SENSITIVITY_DECLARATION_PATH = Path("assets/final_model/sensitivity_declaration_art8.json")


def _read_json(relative: Path, repo: Path) -> dict:
    return json.loads((repo / relative).read_text(encoding="utf-8"))


def load_frozen_candidates(repo: Path = REPO_ROOT) -> dict:
    """The five frozen Artifact 7 configurations: tuned params from the pre-holdout decision rule."""
    rule = _read_json(DECISION_RULE_PATH, repo)
    frozen = rule["frozen_configs"]
    if tuple(frozen) != ART7_FROZEN_KEY_ORDER:
        raise ValueError(f"frozen candidate set changed: {list(frozen)}")
    rf = _read_json(RF_FROZEN_CONFIG_PATH, repo)
    art7 = {
        "primary_metric": (rule["primary_metric"], PRIMARY_METRIC),
        "secondary_metrics": (tuple(rule["secondary_metrics"]), SECONDARY_METRICS),
        "benchmark": (rule["benchmark"], BENCHMARK),
        "random_state": (rf["random_state"], RANDOM_STATE),
    }
    drifted = {k: {"art7": a, "config": c} for k, (a, c) in art7.items() if a != c}
    if drifted:
        raise ValueError(f"config.py disagrees with the Artifact 7 files: {drifted}")
    if rf["params"] != frozen["random_forest"] or rf["n_estimators"] != FIXED_SETTINGS["random_forest"]["n_estimators"]:
        raise ValueError("rf_frozen_config.json disagrees with the decision rule or FIXED_SETTINGS")
    return {name: dict(params) for name, params in frozen.items()}


def load_automl_candidate(repo: Path = REPO_ROOT) -> dict | None:
    """The AutoML champion (`best_model`: estimator, params, cv metric), or None until the search file exists."""
    path = repo / AUTOML_SEARCH_PATH
    if not path.exists():
        return None
    search = json.loads(path.read_text(encoding="utf-8"))
    if "best_model" not in search:
        raise ValueError(f"{AUTOML_SEARCH_PATH} has no best_model")
    return search["best_model"]


if __name__ == "__main__":
    print(json.dumps(load_frozen_candidates(), indent=2))
