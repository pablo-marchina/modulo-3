"""Editable configuration for the Artifact 7 QA harness.

Every list a teammate may need to change lives here, not inside the checks.
Update this file when the frozen decisions, the candidate models or the
result schema change, and the harness keeps working without edits.
"""

# Documentation section the harness grades.
SECTION_HEADING = "### 4.4"

# Candidate models of the frozen Sprint 4 plan. Each entry maps a readable
# name to the identifiers that prove the model was actually fitted.
CANDIDATE_MODELS = {
    "Poisson Regression": ["PoissonRegressor"],
    "Decision Tree": ["DecisionTreeRegressor"],
    "Random Forest": ["RandomForestRegressor"],
    "HGB-Poisson": ["HistGradientBoostingRegressor"],
    "Gradient Boosting": ["GradientBoostingRegressor"],
}
MIN_TUNED_MODELS = 3

# Evidence that hyperparameter optimization happened and is named.
SEARCH_METHOD_TOKENS = [
    "GridSearchCV",
    "RandomizedSearchCV",
    "grid search",
    "random search",
    "ParameterGrid",
    "ParameterSampler",
]
TUNING_EVIDENCE_TOKENS = ["best_params", "best_config", "param_grid", "search_space"]

# Explainability evidence.
EXPLAINABILITY_TOKENS = ["feature_importances_", "permutation_importance"]

# Metric vocabulary. The primary metric must be declared identically in the
# notebook and in the documentation section.
PRIMARY_METRIC = "exposure-weighted MAE"
METRIC_TOKENS = [
    "exposure-weighted MAE",
    "MAE",
    "Poisson deviance",
    "RMSE",
    "R2",
]
# Other spellings that count as the same metric when it is named in the text.
METRIC_ALIASES = {
    "R2": ["R2", "R\u00b2"],
}

# Validation vocabulary that must appear so the protocol is visible.
VALIDATION_TOKENS = ["GroupKFold", "holdout", "fold"]

# Claims frozen out of Sprint 4. Regex boundaries prevent valid V2 fields such
# as `SG_UF_BENEFICIARIO` from being mistaken for the removed V1 `SG_UF` field.
STALE_CLAIM_PATTERNS = {
    "demand_rate": r"\bdemand_rate\b",
    "SG_UF": r"(?<![A-Za-z0-9_])SG_UF(?![A-Za-z0-9_])",
    "143 strata": r"\b143 strata\b",
    "stratum-grain": r"\bstratum-grain\b",
    "70/15/15": r"\b70/15/15\b",
    "LinearRegression": r"\bLinearRegression\b",
    "unique patients": r"\bunique patients\b",
    "patient demand": r"\bpatient demand\b",
    "hidden demand": r"\bhidden demand\b",
}
# `SG_UF` is still the real state column of the raw beneficiary files the Medicina de Grupo
# analysis reads, so in the notebook it is data, not V1 residue. It is only stale in the
# Section 4.4 prose, where the V2 feature must be named `SG_UF_BENEFICIARIO`.
SECTION_ONLY_STALE_CLAIMS = {"SG_UF"}

# Methods that must carry a numbered citation when named in the prose.
# Left side is what appears in the text, and the harness only checks that a
# [N] marker sits in the same paragraph.
METHODS_NEEDING_CITATION = [
    "Cochran",
    "Cramer",
    "Cramér",
    "permutation test",
    "chi-square",
    "GroupKFold",
    "Poisson deviance",
    "permutation importance",
]

# Writing-deduction patterns.
AI_PHRASES = [
    "it is important to note",
    "delve into",
    "it is worth noting",
    "in today's world",
    "a testament to",
    "plays a crucial role",
    "when it comes to",
    "leverage the power",
]
MAX_REPEATED_BOLD_OPENERS = 3  # paragraphs in the section that may open with **

# Placeholders that must never reach the submission.
PLACEHOLDER_TOKENS = ["TODO", "TBD", "XXX", "[INSERT", "FIXME", "Remove this block"]

# The Colab mount point is a documented, machine-independent constant in the
# scaffold, so it is not treated as a machine-specific path.
ABSOLUTE_PATH_PATTERNS = [
    r"(?:^|[\"'\s(=])[A-Za-z]:[\\/]",
    r"/Users/",
    r"/home/[A-Za-z0-9_.-]+/",
]


# Repository hygiene.
# A private identifier is a Google Drive or Docs URL with a path after the
# domain. A bare mention of the domain in the prose is not an identifier. The
# patterns escape the dots, so this file never contains a literal domain and
# the scan does not flag the harness itself.
PRIVATE_URL_PATTERNS = [
    r"(?:drive|docs)\.google\.com/[^\s)\]\"'>`]+",
]

# Submission-facing files receive broader editorial hygiene checks.
DELIVERABLE_TEXT_PATHS = [
    "README.md",
    "documents/documentation.md",
    "documents/extras/evidence_framework_4_4.md",
    "notebooks/1_data_download.ipynb",
    "notebooks/7_model_comparison.ipynb",
]

# Raw data and archives must never be tracked. The one exception is the
# committed result tables: they live in RESULTS_DIR and are the only tabular
# files allowed under version control, so the result-schema check below and
# this rule describe the same folder instead of contradicting each other.
FORBIDDEN_TRACKED_SUFFIXES = [".zip", ".7z", ".rar", ".csv", ".parquet", ".xlsx"]
TRACKED_SUFFIX_ALLOWLIST = ["requirements.csv"]  # exact file names kept on purpose
AI_ARTIFACT_NAMES = [
    ".claude",
    "CLAUDE.md",
    ".aider",
    ".cursor",
    "agent.md",
    "AGENTS.md",
    "chatgpt",
]

# Canonical committed evidence contracts. ART-7 freezes JSON/Markdown evidence,
# not ad hoc CSV tables.
RESULTS_DIR = "assets/model_comparison/results"
TRACKED_DIR_ALLOWLIST = [RESULTS_DIR + "/"]
RESULT_CONTRACTS = {
    "unified_development_model_comparison_202507.json": {
        "top_level": ["artifact", "reference_month", "records", "sealed_holdout_used"],
        "record": ["model", "role", "cv_test_mae", "cv_mae_std", "data_scope", "sealed_holdout_used"],
    },
    "decision_rule_preholdout_202507.json": {
        "top_level": ["artifact", "declared_before_holdout", "sealed_holdout_used", "frozen_configs", "near_tie_std_fraction"],
        "record": [],
    },
    "sealed_holdout_comparison_202507.json": {
        "top_level": ["artifact", "reference_month", "records", "holdout_decision", "sealed_holdout_used"],
        "record": ["model", "role", "sealed_exposure_weighted_mae", "sealed_event_count_mae", "sealed_poisson_deviance", "data_scope", "sealed_holdout_used"],
    },
    "sealed_holdout_lock_202507.json": {
        "top_level": ["artifact", "reference_month", "rule_artifact", "sealed_metrics", "holdout_decision"],
        "record": [],
    },
}
EXPLAINABILITY_FILES = [
    "feature_importance.md",
    "feature_ablation_summary.md",
    "explainability_feature_review.md",
]


# Canonical tracked Markdown tables and the columns each must carry.
REFERENCE_MONTH = "202507"
CANONICAL_MARKDOWN = {
    f"same_metrics_model_comparison_{REFERENCE_MONTH}.md": [
        "model", "role", "cv_test_mae", "cv_event_count_mae", "cv_poisson_deviance",
        "cv_mae_std", "train_validation_gap",
    ],
}

# Default paths, all relative to the repository root.
DEFAULT_NOTEBOOK = "notebooks/7_model_comparison.ipynb"
DEFAULT_DOC = "documents/documentation.md"
DEFAULT_RESULTS = RESULTS_DIR

# Where --execute writes the re-executed notebook. Git-ignored.
EXECUTION_DIR = ".qa_run"
