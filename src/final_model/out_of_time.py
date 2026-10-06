"""Month loader and candidate scoring for the Artifact 8 out-of-time test.

Part 1, the loader (#201). `load_test_months` reads the five test months (202508 to 202512) from the 2025 panel and checks each
one before anything is scored. A month that fails any check is blocked and dropped with its reasons,
never repaired and never zero-filled (`preregistration_art8.json`, `test_scope.month_gate`). The caller
applies the rest of the rule: with fewer than 3 months passing, no challenger can replace the table.

What the loader does and does not touch:
- it reads only the months in `config.TEST_MONTHS`; any other month, July included, is refused;
- the expected columns, state, service, age bucket and sex values are fixed below, and the expected
  municipality set and state of each municipality come from the July split manifest, so no other
  month's file is read to learn what "complete" means;
- the `split` label of every row is taken from that manifest and overwrites whatever the month file
  carries, so the sealed municipalities are the same 93 in every month and are never recomputed;
- it fits and scores nothing.

Part 2, the scoring (#202). `fit_candidates` fits the seven pre-registered candidates once on the July
development rows (the stratified rate table through `scoring.py`, the five frozen Artifact 7
configurations, and the AutoML champion through `best_model.refit_code`), and `score_months` scores them
on the loaded months and pooled, for the primary and the two secondary metrics, on all municipalities,
the development subset and the sealed subset, and per service. Nothing is tuned and no Aug-Dec row ever
reaches a fit: the fit functions take only the July frame. This module applies no decision rule and
writes no lock; `primary_inputs` reshapes the results for `decision_rule.decide`.

    python -m unittest discover -s tests -p test_out_of_time.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.tree import DecisionTreeRegressor

try:
    from . import config, decision_rule, scoring
except ImportError:  # run outside the package
    import config  # type: ignore[no-redef]
    import decision_rule  # type: ignore[no-redef]
    import scoring  # type: ignore[no-redef]
eb = scoring.eb  # the shared evaluation module scoring.py already puts on sys.path

PANEL_DIR = Path("data/interim/panel_2025")
PANEL_FILE = "modeling_dataset_v2_{month}.csv"

EXPECTED_COLUMNS = (
    config.GROUP_COLUMN, config.STATE_COLUMN, "category", "age_bucket", "SEXO",
    config.EXPOSURE_COLUMN, "claim_count", "rate_per_link", config.TARGET_COLUMN, config.SPLIT_COLUMN,
)
STATES = ("AC", "AM", "AP", "PA", "RO", "RR", "TO")
AGE_BUCKETS = ("<40", "40-49", "50-59", "60-69", "70+", "Unknown")
SEXES = ("Feminino", "Masculino")
STRATUM_KEYS = [config.GROUP_COLUMN, "category", "age_bucket", "SEXO"]
DEVELOPMENT, SEALED = "development", "sealed_holdout"
EXPECTED_SEALED_MUNICIPALITIES = 93  # preregistration_art8.json: test_scope.secondary_populations, checked by check_preregistration
EXPECTED_MUNICIPALITIES = 450  # the North Region municipalities of the July split manifest (357 development, 93 sealed)
RATE_TOLERANCE = 1e-6  # rate_per_1000 must equal claim_count / exposure * 1000 (the #185 grain invariant)


@dataclass
class LoadedMonths:
    """Months that passed (month code -> frame, with `split` from the manifest) and the blocked ones."""

    months: dict[str, pd.DataFrame] = field(default_factory=dict)
    blocked: list[dict] = field(default_factory=list)  # [{"month": "202509", "reasons": ["..."]}]

    @property
    def available(self) -> list[str]:
        return sorted(self.months)


def load_split_manifest(path: Path, sealed_lock: Path | None = None) -> pd.DataFrame:
    """The July municipality split: one row per municipality, with its state and development/sealed label.

    Besides its own consistency it must hold the expected total of municipalities and, when `sealed_lock` is
    given, the same number of sealed municipalities as the Artifact 7 sealed-holdout lock (which records the
    count, not the list of municipalities).
    """
    manifest = pd.read_csv(path, dtype={config.GROUP_COLUMN: str})
    needed = {config.GROUP_COLUMN, config.STATE_COLUMN, config.SPLIT_COLUMN}
    if not needed <= set(manifest.columns):
        raise ValueError(f"{path} lacks the columns {sorted(needed - set(manifest.columns))}")
    if manifest[config.GROUP_COLUMN].duplicated().any():
        raise ValueError(f"{path} lists a municipality more than once")
    labels = set(manifest[config.SPLIT_COLUMN])
    if labels != {DEVELOPMENT, SEALED}:
        raise ValueError(f"{path} has split labels {sorted(labels)}, expected development and sealed_holdout")
    if len(manifest) != EXPECTED_MUNICIPALITIES:
        raise ValueError(f"{path} lists {len(manifest)} municipalities, expected {EXPECTED_MUNICIPALITIES}")
    sealed = int((manifest[config.SPLIT_COLUMN] == SEALED).sum())
    if sealed != EXPECTED_SEALED_MUNICIPALITIES:
        raise ValueError(f"{path} seals {sealed} municipalities, the pre-registration fixes {EXPECTED_SEALED_MUNICIPALITIES}")
    if sealed_lock is not None:
        recorded = json.loads(Path(sealed_lock).read_text(encoding="utf-8"))["n_municipalities"]
        if recorded != sealed:
            raise ValueError(f"{path} seals {sealed} municipalities but the Artifact 7 sealed-holdout lock records {recorded}")
    return manifest


def check_month(df: pd.DataFrame, manifest: pd.DataFrame) -> list[str]:
    """Reasons the month must be blocked; an empty list means it passes."""
    if len(df) == 0:
        return ["the file has no data rows"]
    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    extra = [c for c in df.columns if c not in EXPECTED_COLUMNS]
    if missing or extra:
        reasons = []
        if missing:
            reasons.append(f"missing columns {missing}")
        if extra:
            reasons.append(f"unexpected columns {extra}")
        return reasons  # nothing below is meaningful without the schema

    reasons = []
    for column, allowed in (("category", config.SERVICES), (config.STATE_COLUMN, STATES),
                            ("age_bucket", AGE_BUCKETS), ("SEXO", SEXES)):
        unknown = sorted(set(df[column].dropna().astype(str)) - set(allowed))
        if unknown or df[column].isna().any():
            reasons.append(f"{column} has values outside the expected set: {unknown or 'missing values'}")

    exposure = pd.to_numeric(df[config.EXPOSURE_COLUMN], errors="coerce")
    if not np.isfinite(exposure).all() or (exposure <= 0).any():
        reasons.append(f"{config.EXPOSURE_COLUMN} is not positive and finite in every row "
                       f"({int((~np.isfinite(exposure) | (exposure <= 0)).sum())} rows)")
    claims = pd.to_numeric(df["claim_count"], errors="coerce")
    if not np.isfinite(claims).all() or (claims < 0).any() or (claims != np.floor(claims)).any():
        reasons.append("claim_count is not a finite, non-negative whole number in every row")
    rate = pd.to_numeric(df[config.TARGET_COLUMN], errors="coerce")
    if not np.isfinite(rate).all() or (rate < 0).any():
        reasons.append(f"{config.TARGET_COLUMN} is not finite and non-negative in every row")
    elif not reasons and ((claims / exposure * 1000 - rate).abs() > RATE_TOLERANCE).any():
        reasons.append(f"{config.TARGET_COLUMN} does not equal claim_count / {config.EXPOSURE_COLUMN} * 1000")

    link = pd.to_numeric(df["rate_per_link"], errors="coerce")
    if not np.isfinite(link).all() or (link < 0).any():
        reasons.append("rate_per_link is not finite and non-negative in every row")
    elif np.isfinite(rate).all() and ((link * 1000 - rate).abs() > RATE_TOLERANCE).any():
        reasons.append("rate_per_link * 1000 does not equal rate_per_1000")

    keys = df[STRATUM_KEYS].astype(str)
    if keys.duplicated().any():
        reasons.append(f"{int(keys.duplicated().sum())} duplicate municipality, service, age bucket and sex cells")
    reasons += coverage_problems(df)

    expected = set(manifest[config.GROUP_COLUMN])
    found = set(df[config.GROUP_COLUMN].astype(str))
    if found != expected:
        reasons.append(f"municipality set differs from the manifest ({len(expected - found)} absent, "
                       f"{len(found - expected)} unexpected)")
    else:
        state_of = manifest.set_index(config.GROUP_COLUMN)[config.STATE_COLUMN]
        wrong_state = (df[config.GROUP_COLUMN].astype(str).map(state_of) != df[config.STATE_COLUMN].astype(str)).sum()
        if wrong_state:
            reasons.append(f"{int(wrong_state)} rows carry a state that differs from the manifest")
    return reasons


def coverage_problems(df: pd.DataFrame) -> list[str]:
    """The month must be a complete table, not just a schema-valid one.

    Exposure is one value per (municipality, age bucket, sex) cell shared by the five services, so every cell
    present must carry all five services with the same exposure. Every known age bucket must also appear for
    both sexes somewhere in the month (the unknown bucket may be absent), and every service must appear. The
    coverage is pooled over the month, not per state, so a small state never drops a valid month. A month with a
    whole service or stratum missing would otherwise be scored and shift the pooled metric silently.
    """
    cell = [config.GROUP_COLUMN, "age_bucket", "SEXO"]
    by_cell = df.groupby(cell, observed=True)
    reasons = []
    missing_service = int((by_cell["category"].nunique() != len(config.SERVICES)).sum())
    if missing_service:
        reasons.append(f"{missing_service} municipality, age bucket and sex cells do not carry all {len(config.SERVICES)} services")
    absent = sorted(set(config.SERVICES) - set(df["category"].astype(str)))
    if absent:
        reasons.append(f"services absent from the month: {absent}")
    shifting = int((by_cell[config.EXPOSURE_COLUMN].nunique() != 1).sum())
    if shifting:
        reasons.append(f"{shifting} cells carry a different exposure in different services (it must be one value per cell)")
    known = [a for a in AGE_BUCKETS if a != "Unknown"]
    present = set(zip(df["age_bucket"].astype(str), df["SEXO"].astype(str)))
    missing = [(age, sex) for age in known for sex in SEXES if (age, sex) not in present]
    if missing:
        reasons.append(f"{len(missing)} age bucket and sex strata are missing from the month: {missing}")
    return reasons


def load_test_months(repo: Path = config.REPO_ROOT, months=config.TEST_MONTHS, panel_dir: Path = PANEL_DIR,
                     manifest_path: Path = config.SPLIT_MANIFEST_PATH) -> LoadedMonths:
    """Read and check the test months; return those that pass and the blocked ones with their reasons."""
    not_test = [m for m in months if m not in config.TEST_MONTHS]
    if not_test:
        raise ValueError(f"only the test months {config.TEST_MONTHS} may be read, got {not_test}")
    manifest = load_split_manifest(repo / manifest_path, repo / config.SEALED_LOCK_PATH)
    label_of = manifest.set_index(config.GROUP_COLUMN)[config.SPLIT_COLUMN]

    result = LoadedMonths()
    for month in months:
        path = repo / panel_dir / PANEL_FILE.format(month=month)
        if not path.is_file():
            result.blocked.append({"month": month, "reasons": [f"{path.name} not found"]})
            continue
        try:
            df = pd.read_csv(path, dtype={config.GROUP_COLUMN: str})
        except pd.errors.EmptyDataError:
            result.blocked.append({"month": month, "reasons": ["the file is empty"]})
            continue
        except (pd.errors.ParserError, UnicodeDecodeError) as exc:
            result.blocked.append({"month": month, "reasons": [f"the file cannot be read: {exc}"]})
            continue
        reasons = check_month(df, manifest)
        if reasons:
            result.blocked.append({"month": month, "reasons": reasons})
            continue
        df = df.copy()
        df[config.SPLIT_COLUMN] = df[config.GROUP_COLUMN].map(label_of)  # from the manifest, never recomputed
        result.months[month] = df
    return result


# --- Part 2: fit once on July development, score the months --------------------------------------
FIT_FILE = Path("data/interim") / f"modeling_dataset_v2_{config.FIT_MONTH}.csv"
MODEL_CLASSES = {
    "poisson_regression": PoissonRegressor,
    "decision_tree": DecisionTreeRegressor,
    "random_forest": RandomForestRegressor,
    "hgb_poisson": HistGradientBoostingRegressor,
    "gradient_boosting": GradientBoostingRegressor,
}
POOLED, ALL = "pooled", "all"
POPULATIONS = (ALL, DEVELOPMENT, SEALED)
METRIC_FUNCTIONS = {
    "exposure_weighted_mae": eb.exposure_weighted_mae,
    "event_count_mae": eb.event_count_mae,
    "poisson_deviance": lambda y, p, w: eb.safe_mean_poisson_deviance(y, p),
}
# Reproducing the Artifact 7 development scores: the Poisson solver differs in late decimals across
# machines (the committed notebook records 1.1368 to 1.1408 on the same data), the other models do not.
REPRODUCTION_TOLERANCE = {"poisson_regression": 5e-3}
DEFAULT_REPRODUCTION_TOLERANCE = 1e-4


def load_fit_frame(repo: Path = config.REPO_ROOT, path: Path = FIT_FILE,
                   manifest_path: Path = config.SPLIT_MANIFEST_PATH) -> pd.DataFrame:
    """The July development rows every candidate is fit on (the sealed rows are dropped on load)."""
    manifest = load_split_manifest(repo / manifest_path, repo / config.SEALED_LOCK_PATH)
    df = pd.read_csv(repo / path, dtype={config.GROUP_COLUMN: str})
    label_of = manifest.set_index(config.GROUP_COLUMN)[config.SPLIT_COLUMN]
    if not (df[config.GROUP_COLUMN].map(label_of) == df[config.SPLIT_COLUMN]).all():
        raise ValueError(f"{path.name} carries split labels that differ from the manifest")
    return df.loc[df[config.SPLIT_COLUMN] == DEVELOPMENT].reset_index(drop=True)


def _check_fit_frame(fit_df: pd.DataFrame) -> None:
    if config.SPLIT_COLUMN not in fit_df.columns:
        raise KeyError("the fit frame needs the split column so the development-only boundary can be checked")
    if fit_df.empty or (fit_df[config.SPLIT_COLUMN] != DEVELOPMENT).any():
        raise ValueError("candidates are fit on development rows only; the fit frame is empty or holds other rows")


def encode(df: pd.DataFrame, columns=None) -> pd.DataFrame:
    """One-hot features exactly as Artifact 7 builds them; `columns` aligns a scored frame to the fit."""
    x = pd.get_dummies(df[config.FEATURE_COLS], columns=config.FEATURE_COLS).astype(float)
    return x if columns is None else x.reindex(columns=columns, fill_value=0.0)


def make_estimator(name: str, params: dict):
    return MODEL_CLASSES[name](**config.FIXED_SETTINGS[name], **params)


def fit_candidates(fit_df: pd.DataFrame, repo: Path = config.REPO_ROOT, require_automl: bool = True) -> dict:
    """Fit every pre-registered candidate once on `fit_df` (July development rows) and freeze it.

    Returns candidate name -> a function that maps a frame to its predicted `rate_per_1000`. The
    candidates are the rate table, the five frozen Artifact 7 configurations and the AutoML champion.
    """
    _check_fit_frame(fit_df)
    y = fit_df[config.TARGET_COLUMN].to_numpy(float)
    weight = fit_df[config.EXPOSURE_COLUMN].to_numpy(float)

    table = scoring.fit_rate_table(fit_df, model_version=config.FIT_MONTH)
    predictors = {config.BENCHMARK: lambda df: scoring.predict(df, table, "OUT_OF_TIME")["predicted_rate_per_1000"].to_numpy(float)}

    x = encode(fit_df)
    for name, params in config.load_frozen_candidates(repo).items():
        model = make_estimator(name, params).fit(x, y, sample_weight=weight)
        predictors[name] = lambda df, m=model, c=tuple(x.columns): m.predict(encode(df, c))

    champion = config.load_automl_candidate(repo)
    if champion is None:
        if require_automl:
            raise FileNotFoundError(f"{config.AUTOML_SEARCH_PATH} is missing; the AutoML slot cannot be filled")
    else:
        namespace = {"train_df": fit_df}
        exec(champion["refit_code"], namespace)  # the file's own refit recipe, params exactly as saved
        predictors[decision_rule.AUTOML] = lambda df, ns=namespace: ns["model"].predict(ns["encode"](df))
    return predictors


def _metrics(y, pred, weight) -> dict:
    return {name: float(fn(y, pred, weight)) for name, fn in METRIC_FUNCTIONS.items()}


def score_months(predictors: dict, months: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Score every candidate on each month and pooled over all of them.

    Long table with columns candidate, month (a month code or "pooled"), population ("all",
    "development" or "sealed_holdout"), service ("all" or one of the five), metric, value. A subset with
    no rows (for example the development population of a frame that only holds sealed rows) is skipped.
    """
    if not months:
        raise ValueError("no month to score")
    frames = pd.concat([df.assign(_month=month) for month, df in sorted(months.items())], ignore_index=True)
    rows = []
    for name, predict in predictors.items():
        pred = np.asarray(predict(frames), dtype=float)
        if not np.isfinite(pred).all():
            raise ValueError(f"{name}: non-finite predictions; refusing to score")
        for scope in [*sorted(months), POOLED]:
            in_scope = np.ones(len(frames), bool) if scope == POOLED else (frames["_month"] == scope).to_numpy()
            for population in POPULATIONS:
                in_pop = in_scope if population == ALL else in_scope & (frames[config.SPLIT_COLUMN] == population).to_numpy()
                for service in (ALL, *config.SERVICES):
                    keep = in_pop if service == ALL else in_pop & (frames["category"] == service).to_numpy()
                    if not keep.any():
                        continue
                    values = _metrics(frames.loc[keep, config.TARGET_COLUMN].to_numpy(float), pred[keep],
                                      frames.loc[keep, config.EXPOSURE_COLUMN].to_numpy(float))
                    rows.extend({"candidate": name, "month": scope, "population": population, "service": service,
                                 "metric": metric, "value": value} for metric, value in values.items())
    return pd.DataFrame(rows)


def primary_inputs(results: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """The decision inputs: the primary metric on all municipalities, per month and pooled."""
    primary = results[(results["metric"] == config.PRIMARY_METRIC) & (results["population"] == ALL)
                      & (results["service"] == ALL)]
    monthly = primary.loc[primary["month"] != POOLED, ["candidate", "month", "value"]].reset_index(drop=True)
    pooled = primary.loc[primary["month"] == POOLED].set_index("candidate")["value"]
    return monthly, pooled


def score_candidates(fit_df: pd.DataFrame, months: dict[str, pd.DataFrame], repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """Fit once on `fit_df`, then score the months: the one call the out-of-time script makes."""
    return score_months(fit_candidates(fit_df, repo), months)


def reproduce_art7_development(fit_df: pd.DataFrame, repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """Re-score the frozen configurations and the rate table with the Artifact 7 development CV (July only).

    Compares each cv_test_mae with the value in `decision_rule_preholdout_202507.json`, and the AutoML champion
    with the CV score recorded in its frozen search file (`reproduce_automl_cv`). This reads no month other than
    the fit frame, so it can be run freely while the scoring is being built.
    """
    _check_fit_frame(fit_df)
    art7 = json.loads((repo / config.DECISION_RULE_PATH).read_text(encoding="utf-8"))
    y = fit_df[config.TARGET_COLUMN].to_numpy(float)
    weight = fit_df[config.EXPOSURE_COLUMN].to_numpy(float)
    groups = fit_df[config.GROUP_COLUMN].to_numpy()
    x = encode(fit_df)
    reference = dict(art7["development_cv_test_mae"])
    reference[config.BENCHMARK] = art7["benchmark_development_cv_test_mae"]

    def benchmark_fit_predict(train_idx, val_idx):
        table = eb.fit_stratified_rate_benchmark(fit_df.iloc[train_idx], split_col=None)
        return (eb.predict_stratified_rate_benchmark(table, fit_df.iloc[train_idx]),
                eb.predict_stratified_rate_benchmark(table, fit_df.iloc[val_idx]))

    rows = []
    _, summary = eb.grouped_oof_evaluation(benchmark_fit_predict, y, groups, weight, split=fit_df[config.SPLIT_COLUMN])
    rows.append((config.BENCHMARK, summary["cv_test_mae"]))
    for name, params in config.load_frozen_candidates(repo).items():
        _, summary = eb.estimator_oof_evaluation(lambda n=name, p=params: make_estimator(n, p), x, y, groups, weight,
                                                 split=fit_df[config.SPLIT_COLUMN])
        rows.append((name, summary["cv_test_mae"]))
    out = pd.DataFrame(rows, columns=["candidate", "reproduced"])
    out["art7"] = out["candidate"].map(reference)
    out["abs_diff"] = (out["reproduced"] - out["art7"]).abs()
    out["tolerance"] = out["candidate"].map(lambda n: REPRODUCTION_TOLERANCE.get(n, DEFAULT_REPRODUCTION_TOLERANCE))
    out["within_tolerance"] = out["abs_diff"] <= out["tolerance"]
    return pd.concat([out, reproduce_automl_cv(fit_df, repo)], ignore_index=True)


def reproduce_automl_cv(fit_df: pd.DataFrame, repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """Refit the AutoML champion through its own `refit_code` on each development fold and compare the CV score.

    The champion is the likeliest challenger to qualify and the test is scored once, so a refit that no longer
    reproduces the `cv_exposure_weighted_mae` recorded in the frozen search file must stop the run before any
    month is scored. Returns one row in the same shape as `reproduce_art7_development` (empty without the file).
    """
    _check_fit_frame(fit_df)
    champion = config.load_automl_candidate(repo)
    columns = ["candidate", "reproduced", "art7", "abs_diff", "tolerance", "within_tolerance"]
    if champion is None:
        return pd.DataFrame(columns=columns)
    y = fit_df[config.TARGET_COLUMN].to_numpy(float)
    weight = fit_df[config.EXPOSURE_COLUMN].to_numpy(float)
    groups = fit_df[config.GROUP_COLUMN].to_numpy()

    def fit_predict(train_idx, val_idx):
        namespace = {"train_df": fit_df.iloc[train_idx]}
        exec(champion["refit_code"], namespace)  # the file's own refit recipe, params exactly as saved
        predict = lambda frame: namespace["model"].predict(namespace["encode"](frame))  # noqa: E731
        return predict(fit_df.iloc[train_idx]), predict(fit_df.iloc[val_idx])

    _, summary = eb.grouped_oof_evaluation(fit_predict, y, groups, weight, split=fit_df[config.SPLIT_COLUMN])
    recorded = float(champion["cv_exposure_weighted_mae"])
    tolerance = REPRODUCTION_TOLERANCE.get(decision_rule.AUTOML, DEFAULT_REPRODUCTION_TOLERANCE)
    reproduced = float(summary["cv_test_mae"])
    return pd.DataFrame([{"candidate": decision_rule.AUTOML, "reproduced": reproduced, "art7": recorded,
                          "abs_diff": abs(reproduced - recorded), "tolerance": tolerance,
                          "within_tolerance": abs(reproduced - recorded) <= tolerance}], columns=columns)


# --- Part 3: preflight, hashes, reporting blocks and the lock (scripts/evaluate_out_of_time_once.py) ---
def sha256_lf(path: Path) -> str:
    """sha256 of the file with CRLF read as LF, the convention of the pre-registration's hashes."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def registered_sealed_count(pre: dict) -> int:
    """The sealed municipality count the pre-registration states, read from its text."""
    for entry in pre["test_scope"]["secondary_populations"]:
        found = re.fullmatch(r"sealed-municipality subset only \((\d+) municipalities\)", entry.strip())
        if found:
            return int(found.group(1))
    raise ValueError("the pre-registration does not state the sealed municipality count in test_scope.secondary_populations")


def check_preregistration(repo: Path = config.REPO_ROOT) -> dict:
    """Check that the pre-registration and `config.py` still say the same thing; raise listing every mismatch.

    Returns the pre-registration. The margin and tie order are cross-checked by `decision_rule.load_rule`.
    """
    pre = json.loads((repo / config.PREREGISTRATION_PATH).read_text(encoding="utf-8"))
    candidates = pre["candidates"]
    expected = {
        "test months": (pre["test_scope"]["months"], list(config.TEST_MONTHS)),
        "fit month": (pre["fit_scope"]["reference_month"], config.FIT_MONTH),
        "features": (pre["features"], list(config.FEATURE_COLS)),
        "target": (pre["target"], config.TARGET_COLUMN),
        "exposure": (pre["exposure"], config.EXPOSURE_COLUMN),
        "primary metric": (pre["metrics"]["primary"], config.PRIMARY_METRIC),
        "secondary metrics": (pre["metrics"]["secondary"], list(config.SECONDARY_METRICS)),
        "frozen configurations": (candidates["frozen_artifact7_configs"], config.load_frozen_candidates(repo)),
        "fixed settings": (candidates["fixed_settings"], config.FIXED_SETTINGS),
        "AutoML source": (candidates["automl_slot"]["source"], str(config.AUTOML_SEARCH_PATH)),
        "sealed municipalities": (registered_sealed_count(pre), EXPECTED_SEALED_MUNICIPALITIES),
    }
    problems = [f"{name}: pre-registration {got!r} != config {want!r}" for name, (got, want) in expected.items() if got != want]
    for name, entry in pre["art7_inputs"].items():
        path = repo / entry["path"]
        if not path.is_file() or sha256_lf(path) != entry["sha256_lf"]:
            problems.append(f"Artifact 7 input {name} is missing or differs from its registered hash")
    decision_rule.load_rule(repo)  # margin against the ART 7 files, month rule and tie order
    if problems:
        raise ValueError("the pre-registration and the code disagree:\n  " + "\n  ".join(problems))
    return pre


def _git(repo: Path, *args) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)
    except FileNotFoundError as exc:  # no git binary (for example a slim CI image): a failure, never "uncommitted"
        raise RuntimeError("git is not installed or not on PATH") from exc


def git_state(repo: Path, paths) -> dict:
    """HEAD commit and whether each path is tracked and unmodified (the registration predates the test).

    A git failure raises; it is never reported as "uncommitted".
    """
    head = _git(repo, "rev-parse", "HEAD")
    if head.returncode != 0:
        raise RuntimeError(f"git could not read HEAD in {repo}: {head.stderr.strip()}")
    state = {"commit": head.stdout.strip(), "clean": {}}
    for path in paths:
        listed = _git(repo, "ls-files", "--error-unmatch", str(path))
        if listed.returncode not in (0, 1):  # 1 means "not tracked"
            raise RuntimeError(f"git ls-files failed for {path}: {listed.stderr.strip()}")
        status = _git(repo, "status", "--porcelain", "--", str(path))
        if status.returncode != 0:
            raise RuntimeError(f"git status failed for {path}: {status.stderr.strip()}")
        state["clean"][str(path)] = listed.returncode == 0 and not status.stdout.strip()
    return state


def load_sensitivity_declaration(repo: Path = config.REPO_ROOT) -> dict:
    """The sensitivity analysis declared before any month is scored (option 2 of the reporting-lag decision)."""
    path = repo / config.SENSITIVITY_DECLARATION_PATH
    if not path.is_file():
        raise FileNotFoundError(f"{config.SENSITIVITY_DECLARATION_PATH} is missing; the sensitivity analysis must be declared before scoring")
    declaration = json.loads(path.read_text(encoding="utf-8"))
    for section, keys in (("analysis", ("months",)), ("volume_diagnostic", ("reference_months", "flag_below_ratio"))):
        if not isinstance(declaration.get(section), dict):
            raise ValueError(f"the sensitivity declaration has no {section!r} section")
        absent = [k for k in keys if k not in declaration[section]]
        if absent:
            raise ValueError(f"the sensitivity declaration's {section!r} section lacks {absent}")
    for name, months in (("analysis.months", declaration["analysis"]["months"]),
                         ("volume_diagnostic.reference_months", declaration["volume_diagnostic"]["reference_months"])):
        if not months or not set(months) <= set(config.TEST_MONTHS):
            raise ValueError(f"the declared {name} {months} must be a non-empty subset of {config.TEST_MONTHS}")
    ratio = float(declaration["volume_diagnostic"]["flag_below_ratio"])
    if not 0 < ratio < 1:
        raise ValueError("volume_diagnostic.flag_below_ratio must be between 0 and 1")
    return declaration


def sensitivity_analysis(predictors: dict, months: dict[str, pd.DataFrame], rule: dict, declaration: dict) -> dict:
    """The registered rule applied to the declared months only. Reported, never deciding."""
    chosen = [m for m in declaration["analysis"]["months"] if m in months]
    if not chosen:
        return {"available": False, "reason": "none of the declared months passed the completeness gate", "role": "reported, not deciding"}
    results = score_months(predictors, {m: months[m] for m in chosen})
    monthly, pooled = primary_inputs(results)
    return {"available": True, "role": "reported, not deciding", "months": chosen,
            "decision": decision_rule.decide(monthly, pooled, rule)}


def volume_diagnostics(months: dict[str, pd.DataFrame], declaration: dict) -> dict:
    """Claim events per 1000 beneficiaries by state and month against the declared reference months.

    Exposure is counted once per (municipality, age bucket, sex) cell, not once per service. A state-month
    below the declared ratio of its reference volume is flagged as possibly still being reported. Reported,
    never blocking: a month is only ever dropped by the completeness gate.
    """
    spec = declaration["volume_diagnostic"]
    cell = [config.GROUP_COLUMN, "age_bucket", "SEXO"]
    rows = []
    for month, df in sorted(months.items()):
        exposure = df.drop_duplicates(cell).groupby(config.STATE_COLUMN)[config.EXPOSURE_COLUMN].sum()
        events = df.groupby(config.STATE_COLUMN)["claim_count"].sum()
        for state in exposure.index:
            rows.append({"month": month, "state": state, "events": int(events[state]), "exposure": int(exposure[state]),
                         "events_per_1000": float(events[state] / exposure[state] * 1000)})
        rows.append({"month": month, "state": "ALL", "events": int(events.sum()), "exposure": int(exposure.sum()),
                     "events_per_1000": float(events.sum() / exposure.sum() * 1000)})
    table = pd.DataFrame(rows)
    reference_months = [m for m in spec["reference_months"] if m in months]
    if table.empty or not reference_months:
        return {"available": False, "reason": "no reference month passed the completeness gate", "role": "reported, not blocking"}
    reference = table[table["month"].isin(reference_months)].groupby("state")["events_per_1000"].mean()
    table["reference_events_per_1000"] = table["state"].map(reference)
    table["ratio_to_reference"] = table["events_per_1000"] / table["reference_events_per_1000"]
    table["flagged"] = table["ratio_to_reference"] < float(spec["flag_below_ratio"])
    return {"available": True, "role": "reported, not blocking", "reference_months": reference_months,
            "flag_below_ratio": float(spec["flag_below_ratio"]), "rows": table.round(6).to_dict("records")}


def reported_not_deciding(predictors: dict, months: dict[str, pd.DataFrame], results: pd.DataFrame) -> dict:
    """Two items the pre-registration lists under `reported_not_deciding` that the results table does not hold."""
    primary = results[(results["metric"] == config.PRIMARY_METRIC) & (results["population"] == ALL) & (results["service"] == ALL)
                      & (results["month"] != POOLED)]
    dispersion = (primary.groupby("candidate")["value"].agg(minimum="min", maximum="max")
                  .assign(range=lambda t: t["maximum"] - t["minimum"]).round(10).reset_index().to_dict("records"))
    frames = pd.concat(list(months.values()), ignore_index=True)
    observed = frames.groupby(config.STATE_COLUMN)["claim_count"].sum()
    calibration = []
    for name, predict in predictors.items():
        expected = pd.Series(np.asarray(predict(frames), dtype=float) * frames[config.EXPOSURE_COLUMN].to_numpy(float) / 1000,
                             index=frames.index).groupby(frames[config.STATE_COLUMN]).sum()
        calibration += [{"candidate": name, "state": state, "observed_events": int(observed[state]),
                         "predicted_events": round(float(expected[state]), 4),
                         "predicted_over_observed": round(float(expected[state] / observed[state]), 6) if observed[state] else None}
                        for state in observed.index]
    return {"dispersion_range": dispersion, "calibration_by_state": calibration}


def write_lock_atomic(path: Path, text: str, force: bool = False) -> None:
    """Write the lock so a crash can never leave a truncated file at its final path.

    The text goes to a temporary file in the same directory, is flushed and fsynced, and only then reaches
    the final path: by hard link when the lock must not exist yet (which fails if it does; where hard links are
    unavailable, by an exclusive create, which also fails if it exists), by replace for a deliberate `--force`
    overwrite.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if force:
            os.replace(temporary, path)
        else:
            try:
                os.link(temporary, path)  # FileExistsError if the lock is already there
            except FileExistsError:
                raise
            except OSError:
                # No hard links on this filesystem: O_CREAT | O_EXCL keeps the create-once guarantee.
                descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
                    handle.flush()
                    os.fsync(handle.fileno())
        _fsync_directory(path.parent)  # best effort: make the new directory entry durable too
    finally:
        temporary.unlink(missing_ok=True)


def _fsync_directory(directory: Path) -> None:
    try:
        descriptor = os.open(directory, os.O_RDONLY)
    except OSError:
        return  # not every platform lets a directory be opened; the file itself is already fsynced
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def build_lock(repo: Path, pre: dict, loaded: LoadedMonths, fit_df: pd.DataFrame, results: pd.DataFrame | None,
               decision: dict, reproduction: pd.DataFrame, git: dict, reporting: dict | None = None) -> dict:
    """Everything the lock records: the decision, every metric, the reported analyses and the hash of each input."""
    champion = config.load_automl_candidate(repo)
    month_files = {m: repo / PANEL_DIR / PANEL_FILE.format(month=m) for m in config.TEST_MONTHS}
    return {
        "artifact": "out_of_time_lock",
        "issue": "#203",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "frozen; the test is scored once and this file is never overwritten except by a reported protocol deviation (--force)",
        "git": git,
        "preregistration": {"path": str(config.PREREGISTRATION_PATH), "sha256_lf": sha256_lf(repo / config.PREREGISTRATION_PATH)},
        "sensitivity_declaration": {"path": str(config.SENSITIVITY_DECLARATION_PATH),
                                    "sha256_lf": sha256_lf(repo / config.SENSITIVITY_DECLARATION_PATH)},
        "automl_search": {"path": str(config.AUTOML_SEARCH_PATH), "sha256_lf": sha256_lf(repo / config.AUTOML_SEARCH_PATH),
                          "estimator": champion["estimator"] if champion else None},
        "split_manifest": {"path": str(config.SPLIT_MANIFEST_PATH), "sha256_lf": sha256_lf(repo / config.SPLIT_MANIFEST_PATH)},
        "fit": {"month": config.FIT_MONTH, "rows": int(len(fit_df)),
                "municipalities": int(fit_df[config.GROUP_COLUMN].nunique()),
                "source_sha256_lf": sha256_lf(repo / FIT_FILE)},
        "months": {m: {"path": str(PANEL_DIR / PANEL_FILE.format(month=m)), "sha256_lf": sha256_lf(p) if p.is_file() else None,
                       "rows": int(len(loaded.months[m])) if m in loaded.months else None,
                       "passed_completeness_gate": m in loaded.months}
                   for m, p in month_files.items()},
        "blocked_months": loaded.blocked,
        "reproduction_of_art7_development_scores": reproduction.round(10).to_dict("records"),
        "decision": decision,
        "reported_not_deciding": reporting or {},
        "results": [] if results is None else results.round(10).to_dict("records"),
    }
