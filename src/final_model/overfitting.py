"""Overfitting diagnostics for the Artifact 8 candidates, on the July 2025 development rows only.

#194: the train vs validation gap per fold. The candidates are the stratified rate table and the
five frozen Artifact 7 configurations, read through `config.py`. Folds are the Artifact 7
municipality `GroupKFold`; the metric is the exposure-weighted MAE on `rate_per_1000`. The gap is
validation minus training, so a positive gap means the candidate fits its training municipalities
better than unseen ones. The sealed rows are read only to check that no sealed municipality overlaps
development; they are never used for fitting or scoring, and no other month is read.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.tree import DecisionTreeRegressor

try:
    from . import config
except ImportError:  # run outside the package, e.g. from a notebook with src/final_model on sys.path
    import config  # type: ignore[no-redef]

# evaluation_benchmark.py lives in src/evaluation/; add it to sys.path the way notebook 7 does.
_EVALUATION_DIR = str(Path(__file__).resolve().parents[1] / "evaluation")
if _EVALUATION_DIR not in sys.path:
    sys.path.insert(0, _EVALUATION_DIR)
import evaluation_benchmark as eb  # noqa: E402

ESTIMATOR_CLASSES = {
    "poisson_regression": PoissonRegressor,
    "decision_tree": DecisionTreeRegressor,
    "random_forest": RandomForestRegressor,
    "hgb_poisson": HistGradientBoostingRegressor,
    "gradient_boosting": GradientBoostingRegressor,
}
GAP_COLUMNS = ["candidate", "fold", "n_val_rows", "n_val_municipalities", "train_mae", "val_mae", "gap"]


def make_estimator(name: str, params: dict):
    """A fresh, unfitted frozen configuration: its tuned params plus the fixed, untuned settings."""
    return ESTIMATOR_CLASSES[name](**{**config.FIXED_SETTINGS[name], **params})


def load_development_frame(repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """The July 2025 development rows (15,835 rows); raises if a sealed municipality leaked in."""
    path = repo / "data" / "interim" / f"modeling_dataset_v2_{config.FIT_MONTH}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run `pixi run rebuild-modeling-v2`.")
    frame = pd.read_csv(path, dtype={config.GROUP_COLUMN: str})
    dev = frame.loc[frame[config.SPLIT_COLUMN] == "development"].reset_index(drop=True)
    sealed = frame.loc[frame[config.SPLIT_COLUMN] == "sealed_holdout"]
    if dev.empty or sealed.empty:
        raise ValueError("development or sealed rows are missing; the split column looks broken")
    if set(dev[config.GROUP_COLUMN]) & set(sealed[config.GROUP_COLUMN]):
        raise ValueError("a sealed municipality leaked into development")
    return dev


def encode_features(dev: pd.DataFrame) -> pd.DataFrame:
    """One-hot on the four features, encoded as in scripts/evaluate_sealed_holdout_once.py."""
    return pd.get_dummies(dev[config.FEATURE_COLS], columns=config.FEATURE_COLS).astype(float)


def _with_gap(candidate: str, fold_level: pd.DataFrame) -> pd.DataFrame:
    out = fold_level.assign(candidate=candidate)
    out["gap"] = out["val_mae"] - out["train_mae"]
    return out[GAP_COLUMNS]


def train_validation_gap(dev: pd.DataFrame, repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """Train and validation exposure-weighted MAE and their gap, per candidate and fold.

    Returns one row per candidate and fold (6 candidates x 5 folds = 30 rows). `gap` is
    `val_mae - train_mae`. The rate table is scored through `run_grouped_benchmark` and the five
    frozen configurations through `estimator_oof_evaluation`, both from the shared evaluation module.
    """
    dev = dev.reset_index(drop=True)
    groups, exposure = dev[config.GROUP_COLUMN], dev[config.EXPOSURE_COLUMN]
    y, split = dev[config.TARGET_COLUMN], dev[config.SPLIT_COLUMN]
    X = encode_features(dev)

    parts = []
    table_folds, _ = eb.run_grouped_benchmark(dev)
    parts.append(_with_gap(config.BENCHMARK, table_folds))
    for name, params in config.load_frozen_candidates(repo).items():
        folds, _ = eb.estimator_oof_evaluation(
            lambda n=name, p=params: make_estimator(n, p), X, y, groups, exposure, split=split
        )
        parts.append(_with_gap(name, folds))
    return pd.concat(parts, ignore_index=True)


def _selfcheck() -> None:
    """Checks on synthetic data only: `python src/final_model/overfitting.py --selfcheck`."""
    import numpy as np

    rng = np.random.default_rng(0)
    municipalities = [f"m{i:02d}" for i in range(30)]
    strata = pd.MultiIndex.from_product(
        [["AC", "AM"], ["breast_imaging", "radiotherapy"], ["<40", "40-49"], ["Feminino", "Masculino"]],
        names=config.FEATURE_COLS,
    ).to_frame(index=False)
    rows = [strata.assign(**{config.GROUP_COLUMN: m}) for m in municipalities]
    dev = pd.concat(rows, ignore_index=True)
    dev[config.EXPOSURE_COLUMN] = rng.integers(50, 500, len(dev)).astype(float)
    dev[config.TARGET_COLUMN] = rng.gamma(2.0, 2.0, len(dev))
    dev[config.SPLIT_COLUMN] = "development"

    table = train_validation_gap(dev)
    assert list(table.columns) == GAP_COLUMNS
    assert len(table) == 6 * eb.N_SPLITS, len(table)
    assert np.allclose(table["gap"], table["val_mae"] - table["train_mae"]), "gap must be validation minus training"
    assert set(table["candidate"]) == {config.BENCHMARK, *config.ART7_FROZEN_KEY_ORDER}
    assert np.isfinite(table[["train_mae", "val_mae", "gap"]].to_numpy()).all()
    leaked = dev.assign(**{config.SPLIT_COLUMN: "sealed_holdout"})
    try:
        eb.run_grouped_benchmark(leaked)
    except ValueError:
        pass
    else:
        raise AssertionError("a sealed_holdout frame must be refused")
    print("overfitting self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        table = train_validation_gap(load_development_frame())
        summary = table.groupby("candidate", sort=False)[["train_mae", "val_mae", "gap"]].mean()
        print(summary.round(4).to_string())
