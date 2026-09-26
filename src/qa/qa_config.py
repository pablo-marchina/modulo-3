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

# Claims frozen out of Sprint 4. Any of these in the notebook or in the
# graded section is a leftover from the V1 stratum model. `SG_UF` is not
# listed: beneficiary state is still a V2 modeling feature.
STALE_CLAIMS = [
    "demand_rate",
    "143 strata",
    "stratum-grain",
    "70/15/15",
    "LinearRegression",
    "unique patients",
    "patient demand",
    "hidden demand",
]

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

# Folder that holds the committed result tables. Tabular files here are
# allowed by the hygiene rule above and must follow RESULT_SCHEMA.
RESULTS_DIR = "assets/model_comparison/results"
TRACKED_DIR_ALLOWLIST = [RESULTS_DIR + "/"]

# Schema the canonical model-comparison CSV tables must follow. Other result tables are
# per-analysis exports with their own columns, so they are only checked for a well-formed header.
RESULT_SCHEMA = [
    "model",
    "split",
    "exposure_weighted_mae",
    "event_count_mae",
    "poisson_deviance",
]
RESULT_SCHEMA_TABLES = ["unified_development_model_comparison", "same_metrics_model_comparison"]
RESULT_GLOBS = ["*.csv"]

# Canonical tracked JSON artifacts under RESULTS_DIR and the keys each must carry, so the schema
# check validates the committed evidence even when the git-ignored CSV exports are absent.
REFERENCE_MONTH = "202507"
CANONICAL_JSON_SCHEMA = {
    f"unified_development_model_comparison_{REFERENCE_MONTH}.json": [
        "reference_month", "validation_protocol", "sealed_holdout_used", "records",
    ],
    f"sealed_holdout_comparison_{REFERENCE_MONTH}.json": [
        "reference_month", "holdout_decision",
    ],
    f"decision_rule_preholdout_{REFERENCE_MONTH}.json": [
        "near_tie_std_fraction", "development_cv_mae_std",
    ],
}
CANONICAL_RECORD_KEYS = ["model", "cv_test_mae"]

# Canonical tracked Markdown tables and the columns each must carry.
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
