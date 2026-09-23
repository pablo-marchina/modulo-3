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

# Validation vocabulary that must appear so the protocol is visible.
VALIDATION_TOKENS = ["GroupKFold", "holdout", "fold"]

# Claims frozen out of Sprint 4. Any of these in the notebook or in the
# graded section is a leftover from the V1 stratum model.
STALE_CLAIMS = [
    "demand_rate",
    "SG_UF",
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
FORBIDDEN_URL_TOKENS = ["drive.google.com", "docs.google.com"]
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

# Schema every committed result table must follow.
RESULT_SCHEMA = [
    "model",
    "split",
    "exposure_weighted_mae",
    "event_count_mae",
    "poisson_deviance",
]
RESULT_GLOBS = ["*.csv"]

# Default paths, all relative to the repository root.
DEFAULT_NOTEBOOK = "notebooks/7_model_comparison.ipynb"
DEFAULT_DOC = "documents/documentation.md"
DEFAULT_RESULTS = "results"
