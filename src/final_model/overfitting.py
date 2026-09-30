"""Overfitting diagnostics for the Artifact 8 candidates, on the July 2025 development rows only.

#194: the train vs validation gap per fold. #195: repeated municipality-grouped folds (5 seeds x 5 folds)
and the spread of the validation score across them. The candidates are the stratified rate table and the
five frozen Artifact 7 configurations, read through `config.py`. Folds are the Artifact 7
municipality `GroupKFold`; the metric is the exposure-weighted MAE on `rate_per_1000`. The gap is
validation minus training, so a positive gap means the candidate fits its training municipalities
better than unseen ones. The sealed rows are read only to check that no sealed municipality overlaps
development; they are never used for fitting or scoring, and no other month is read.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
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
SEEDS = (0, 1, 2, 3, 4)
REPEATED_COLUMNS = ["candidate", "seed", "fold", "n_val_rows", "n_val_municipalities", "val_mae"]
GAP_COLUMNS = ["candidate", "fold", "n_val_rows", "n_val_municipalities", "train_mae", "val_mae", "gap"]


def make_estimator(name: str, params: dict):
    """A fresh, unfitted frozen configuration: its tuned params plus the fixed, untuned settings."""
    return ESTIMATOR_CLASSES[name](**{**config.FIXED_SETTINGS[name], **params})


def load_development_frame(repo: Path = config.REPO_ROOT) -> pd.DataFrame:
    """The July 2025 development rows (15,835 rows); raises if a sealed municipality leaked in."""
    path = repo / "data" / "interim" / f"modeling_dataset_v2_{config.FIT_MONTH}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run `pixi run rebuild-modeling-v2`.")
    return development_rows(pd.read_csv(path, dtype={config.GROUP_COLUMN: str}))


def development_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """The development rows of `frame`. Sealed rows are read only for the overlap check.

    Raises if either side is empty (the split column looks broken) or if a municipality appears in both.
    """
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


def repeated_grouped_folds(dev: pd.DataFrame, repo: Path = config.REPO_ROOT, seeds=SEEDS) -> pd.DataFrame:
    """Validation exposure-weighted MAE for every candidate over repeated municipality-grouped folds.

    For each seed, municipalities are shuffled into `N_SPLITS` folds (`GroupKFold(shuffle=True,
    random_state=seed)`), so a municipality is never on both sides of a fold and, within a seed, every
    municipality is validated exactly once. Returns one row per candidate, seed and fold
    (6 x 5 x 5 = 150 rows). Seeds are fixed, so a rerun gives identical numbers.
    """
    dev = dev.reset_index(drop=True)
    groups = dev[config.GROUP_COLUMN].to_numpy()
    y = dev[config.TARGET_COLUMN].to_numpy(float)
    w = dev[config.EXPOSURE_COLUMN].to_numpy(float)
    X = encode_features(dev)
    frozen = config.load_frozen_candidates(repo)

    rows = []
    for seed in seeds:
        splitter = GroupKFold(n_splits=eb.N_SPLITS, shuffle=True, random_state=seed)
        for fold, (train_idx, val_idx) in enumerate(splitter.split(y, y, groups)):
            if set(groups[train_idx]) & set(groups[val_idx]):
                raise ValueError(f"seed {seed} fold {fold}: a municipality is on both sides of the split")
            base = {
                "seed": seed,
                "fold": fold,
                "n_val_rows": len(val_idx),
                "n_val_municipalities": int(pd.Series(groups[val_idx]).nunique()),
            }
            table = eb.fit_stratified_rate_benchmark(dev.iloc[train_idx], split_col=config.SPLIT_COLUMN)
            pred = eb.predict_stratified_rate_benchmark(table, dev.iloc[val_idx])
            rows.append({**base, "candidate": config.BENCHMARK,
                         "val_mae": eb.exposure_weighted_mae(y[val_idx], pred, w[val_idx])})
            for name, params in frozen.items():
                model = make_estimator(name, params)
                model.fit(X.iloc[train_idx], y[train_idx], sample_weight=w[train_idx])
                rows.append({**base, "candidate": name,
                             "val_mae": eb.exposure_weighted_mae(y[val_idx], model.predict(X.iloc[val_idx]), w[val_idx])})
    return pd.DataFrame(rows)[REPEATED_COLUMNS]


def repeated_fold_summary(folds: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Spread of the validation score per candidate.

    Returns (summary, seed_means). `summary` has the mean, standard deviation, minimum and maximum over
    all folds and seeds (25 scores per candidate) and the standard deviation of the per-seed means.
    `seed_means` is the mean over each seed's five folds.
    """
    seed_means = folds.groupby(["candidate", "seed"], sort=False)["val_mae"].mean().rename("seed_mean_val_mae").reset_index()
    by_candidate = folds.groupby("candidate", sort=False)["val_mae"]
    summary = pd.DataFrame({
        "n_scores": by_candidate.size(),
        "mean": by_candidate.mean(),
        "std": by_candidate.std(ddof=0),
        "min": by_candidate.min(),
        "max": by_candidate.max(),
        "std_of_seed_means": seed_means.groupby("candidate", sort=False)["seed_mean_val_mae"].std(ddof=0),
    })
    return summary, seed_means


def _selfcheck() -> None:
    """Checks on synthetic data only: `python src/final_model/overfitting.py --selfcheck`."""
    import numpy as np
    from sklearn.model_selection import GroupKFold

    rng = np.random.default_rng(0)
    municipalities = [f"m{i:02d}" for i in range(30)]
    strata = pd.MultiIndex.from_product(
        [["AC", "AM"], ["breast_imaging", "radiotherapy"], ["<40", "40-49"], ["Feminino", "Masculino"]],
        names=config.FEATURE_COLS,
    ).to_frame(index=False)
    dev = pd.concat([strata.assign(**{config.GROUP_COLUMN: m}) for m in municipalities], ignore_index=True)
    dev[config.EXPOSURE_COLUMN] = rng.integers(50, 500, len(dev)).astype(float)
    dev[config.TARGET_COLUMN] = rng.gamma(2.0, 2.0, len(dev))
    dev[config.SPLIT_COLUMN] = "development"

    table = train_validation_gap(dev)
    assert len(table) == 6 * eb.N_SPLITS, len(table)
    assert np.isfinite(table[["train_mae", "val_mae", "gap"]].to_numpy()).all()

    # Independent recomputation of the rate table's fold 0, without the evaluation module: an
    # exposure-weighted mean rate per stratum on the training municipalities, scored on both sides.
    y = dev[config.TARGET_COLUMN].to_numpy()
    w = dev[config.EXPOSURE_COLUMN].to_numpy()
    train_idx, val_idx = next(iter(GroupKFold(n_splits=eb.N_SPLITS).split(y, y, dev[config.GROUP_COLUMN])))
    key = dev[config.FEATURE_COLS].astype(str).agg("|".join, axis=1)
    weighted = pd.DataFrame({"key": key, "num": w * y, "den": w}).iloc[train_idx].groupby("key").sum()
    rate_by_key = weighted["num"] / weighted["den"]

    def ew_mae(idx):
        pred = key.iloc[idx].map(rate_by_key).to_numpy()
        return float(np.sum(w[idx] * np.abs(y[idx] - pred)) / np.sum(w[idx]))

    row = table[(table["candidate"] == config.BENCHMARK) & (table["fold"] == 0)].iloc[0]
    assert np.isclose(row["train_mae"], ew_mae(train_idx)), (row["train_mae"], ew_mae(train_idx))
    assert np.isclose(row["val_mae"], ew_mae(val_idx)), (row["val_mae"], ew_mae(val_idx))
    assert np.isclose(row["gap"], ew_mae(val_idx) - ew_mae(train_idx)), "gap must be validation minus training"

    # This module's own guard: development_rows must refuse an overlap, and a frame without sealed rows.
    sealed = dev.head(3).assign(**{config.SPLIT_COLUMN: "sealed_holdout"})
    development_rows(pd.concat([dev, sealed.assign(**{config.GROUP_COLUMN: "m_sealed"})], ignore_index=True))
    for label, frame in (
        ("overlap", pd.concat([dev, sealed], ignore_index=True)),  # sealed rows share a development municipality
        ("no sealed rows", dev),
    ):
        try:
            development_rows(frame)
        except ValueError:
            continue
        raise AssertionError(f"development_rows must refuse: {label}")
    # Repeated folds: independent recomputation of one seed/fold, and the partition property.
    rep = repeated_grouped_folds(dev, seeds=(0, 1))
    assert len(rep) == 6 * 2 * eb.N_SPLITS, len(rep)
    groups_arr = dev[config.GROUP_COLUMN].to_numpy()
    for seed in (0, 1):
        splits = list(GroupKFold(n_splits=eb.N_SPLITS, shuffle=True, random_state=seed).split(y, y, groups_arr))
        validated = [m for _, val in splits for m in set(groups_arr[val])]
        assert sorted(validated) == sorted(set(groups_arr)), "each municipality is validated exactly once per seed"
    tr, va = list(GroupKFold(n_splits=eb.N_SPLITS, shuffle=True, random_state=1).split(y, y, groups_arr))[2]
    weighted = pd.DataFrame({"key": key, "num": w * y, "den": w}).iloc[tr].groupby("key").sum()
    pred = key.iloc[va].map(weighted["num"] / weighted["den"]).to_numpy()
    by_hand = float(np.sum(w[va] * np.abs(y[va] - pred)) / np.sum(w[va]))
    got = rep[(rep["candidate"] == config.BENCHMARK) & (rep["seed"] == 1) & (rep["fold"] == 2)]["val_mae"].iloc[0]
    assert np.isclose(got, by_hand), (got, by_hand)
    summary, seed_means = repeated_fold_summary(rep)
    assert (summary["n_scores"] == 2 * eb.N_SPLITS).all()
    direct = rep[(rep["candidate"] == config.BENCHMARK) & (rep["seed"] == 0)]["val_mae"].mean()
    assert np.isclose(seed_means[(seed_means["candidate"] == config.BENCHMARK) & (seed_means["seed"] == 0)]["seed_mean_val_mae"].iloc[0], direct)
    print("overfitting self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        dev = load_development_frame()
        table = train_validation_gap(dev)
        print(table.groupby("candidate", sort=False)[["train_mae", "val_mae", "gap"]].mean().round(4).to_string())
        print()
        print(repeated_fold_summary(repeated_grouped_folds(dev))[0].round(4).to_string())
