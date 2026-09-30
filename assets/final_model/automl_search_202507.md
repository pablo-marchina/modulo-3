# Automatic wider model search -- July 2025 (#176)

> Produced by `scripts/run_automl_search_202507.py`. FLAML searched 9 classical learners over the *development* municipalities only (the 4,045 sealed_holdout rows were removed before the search). Same four features, same municipality-GroupKFold(5) protocol and same primary metric `exposure_weighted_mae` as Artifact 7, with seed 42, time budget 300s and a 90-trial cap. No deep learning is allowed.

## Comparison with the current best

| Source | Score (exposure_weighted_mae, lower is better) |
|---|---:|
| Current best -- Artifact 7 stratified-rate benchmark (decision_rule_preholdout_202507.json) | 1.1023 |
| AutoML champion -- histgb | 1.0538 |
| Delta (AutoML - current best) | -0.0485 |

The automatic search **improves on** the current best.

## Champion configuration

`histgb` -- library class `sklearn.ensemble.HistGradientBoostingRegressor`.

Library-native constructor parameters (enough to rebuild the estimator directly):

```python
{
  "categorical_features": "from_dtype",
  "early_stopping": true,
  "interaction_cst": null,
  "l2_regularization": 126.12571893717568,
  "learning_rate": 0.3206465064026392,
  "loss": "squared_error",
  "max_bins": 31,
  "max_depth": null,
  "max_features": 1.0,
  "max_iter": 49,
  "max_leaf_nodes": 925,
  "min_samples_leaf": 33,
  "monotonic_cst": null,
  "n_iter_no_change": 10,
  "quantile": null,
  "random_state": 24092023,
  "scoring": "loss",
  "tol": 1e-07,
  "validation_fraction": 0.1,
  "verbose": 0,
  "warm_start": false
}
```

FLAML's own config names, as reported by the search: `{"l2_regularization": 126.12571893717568, "learning_rate": 0.3206465064026392, "log_max_bin": 5, "max_iter": 49, "max_leaves": 925, "min_samples_leaf": 33, "n_estimators": 49}`.

### Refit recipe (for the out-of-time script)

The one-hot columns in force, in order (20 columns):

```python
["SG_UF_BENEFICIARIO_AC", "SG_UF_BENEFICIARIO_AM", "SG_UF_BENEFICIARIO_AP", "SG_UF_BENEFICIARIO_PA", "SG_UF_BENEFICIARIO_RO", "SG_UF_BENEFICIARIO_RR", "SG_UF_BENEFICIARIO_TO", "category_biopsy_diagnostic", "category_breast_imaging", "category_hormonal_targeted_therapy", "category_other_procedural", "category_radiotherapy", "age_bucket_40_49", "age_bucket_50_59", "age_bucket_60_69", "age_bucket_70_", "age_bucket__40", "age_bucket_Unknown", "SEXO_Feminino", "SEXO_Masculino"]
```

Fit-time behaviour to preserve in a refit:

- `early_stopping` was `'auto'` in the fitted estimator -- sklearn enables it above 10,000 rows, which this development set (15,835 rows) is. It is saved as `True` so a refit on a smaller month keeps early stopping on rather than silently dropping it.
- `HistGradientBoostingRegressor` holds out `validation_fraction=0.1` of the training rows for early stopping, and stops after `n_iter_no_change=10` rounds without improvement. The hold-out is drawn inside each fit and is seeded through `random_state=24092023`, so repeated fits are deterministic. A refit must keep `early_stopping`, `validation_fraction`, `n_iter_no_change` and `random_state` exactly as saved.

```python
import re
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

# NOTE: this estimator holds out validation_fraction=0.1 of the
# training rows for early stopping, and stops after n_iter_no_change=10
# rounds without improvement. Keep early_stopping, validation_fraction,
# n_iter_no_change and random_state exactly as saved below; changing them changes the
# frozen model.

FEATURE_COLS = ['SG_UF_BENEFICIARIO', 'category', 'age_bucket', 'SEXO']
FEATURE_COLUMNS = ['SG_UF_BENEFICIARIO_AC', 'SG_UF_BENEFICIARIO_AM', 'SG_UF_BENEFICIARIO_AP', 'SG_UF_BENEFICIARIO_PA', 'SG_UF_BENEFICIARIO_RO', 'SG_UF_BENEFICIARIO_RR', 'SG_UF_BENEFICIARIO_TO', 'category_biopsy_diagnostic', 'category_breast_imaging', 'category_hormonal_targeted_therapy', 'category_other_procedural', 'category_radiotherapy', 'age_bucket_40_49', 'age_bucket_50_59', 'age_bucket_60_69', 'age_bucket_70_', 'age_bucket__40', 'age_bucket_Unknown', 'SEXO_Feminino', 'SEXO_Masculino']

def encode(df):
    X = pd.get_dummies(df[FEATURE_COLS], columns=FEATURE_COLS).astype(float)
    X.columns = [re.sub(r'[^0-9A-Za-z_]', '_', c) for c in X.columns]
    return X.reindex(columns=FEATURE_COLUMNS, fill_value=0.0)

model = HistGradientBoostingRegressor(**{'categorical_features': 'from_dtype', 'early_stopping': True, 'interaction_cst': None, 'l2_regularization': 126.12571893717568, 'learning_rate': 0.3206465064026392, 'loss': 'squared_error', 'max_bins': 31, 'max_depth': None, 'max_features': 1.0, 'max_iter': 49, 'max_leaf_nodes': 925, 'min_samples_leaf': 33, 'monotonic_cst': None, 'n_iter_no_change': 10, 'quantile': None, 'random_state': 24092023, 'scoring': 'loss', 'tol': 1e-07, 'validation_fraction': 0.1, 'verbose': 0, 'warm_start': False})
model.fit(encode(train_df), train_df['rate_per_1000'],
          sample_weight=train_df['QT_BENEFICIARIO_ATIVO'])
```

Refitting this class with `fitted_params` on the municipality folds reproduces the champion: 1.053840 vs the search's 1.053840 (abs diff 0.00e+00, matches: true).

## Leaderboard (9 learners tried)

|   rank | estimator      |   cv_exposure_weighted_mae | params                                                                                                                                                                                                                                                                                           |
|-------:|:---------------|---------------------------:|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|      1 | histgb         |                     1.0538 | {"l2_regularization": 126.12571893717568, "learning_rate": 0.3206465064026392, "log_max_bin": 5, "max_iter": 49, "max_leaves": 925, "min_samples_leaf": 33, "n_estimators": 49}                                                                                                                  |
|      2 | lgbm           |                     1.0674 | {"colsample_bytree": 1.0, "learning_rate": 0.929122669215643, "log_max_bin": 5, "min_child_samples": 17, "n_estimators": 14, "num_leaves": 18, "reg_alpha": 0.0009765625, "reg_lambda": 0.9294771314576237}                                                                                      |
|      3 | extra_tree     |                     1.0888 | {"max_features": 0.6916898786433087, "max_leaves": 45, "n_estimators": 4}                                                                                                                                                                                                                        |
|      4 | xgb_limitdepth |                     1.1015 | {"colsample_bylevel": 1.0, "colsample_bytree": 1.0, "learning_rate": 0.6911523855179846, "max_depth": 9, "min_child_weight": 1.6188850922885814, "n_estimators": 6, "reg_alpha": 0.009208079347795849, "reg_lambda": 3.025365953812182, "subsample": 1.0}                                        |
|      5 | xgboost        |                     1.1063 | {"colsample_bylevel": 0.9761142820940875, "colsample_bytree": 0.9763763639565334, "learning_rate": 0.17833729167608375, "max_leaves": 38, "min_child_weight": 2.813215490033363, "n_estimators": 26, "reg_alpha": 0.0009765625, "reg_lambda": 6.40085221135825, "subsample": 0.8676989550761623} |
|      6 | rf             |                     1.1686 | {"max_features": 1.0, "max_leaves": 17, "n_estimators": 23}                                                                                                                                                                                                                                      |
|      7 | sgd            |                     2.3844 | {"alpha": 2.4796748560009965e-06, "average": false, "epsilon": 0.030007896821545685, "eta0": 0.006186986876417173, "l1_ratio": 0.9999999999999999, "learning_rate": "invscaling", "loss": "epsilon_insensitive", "penalty": "None", "power_t": 0.7762048154473785}                               |
|      8 | catboost       |                     2.4401 | {"early_stopping_rounds": 13, "learning_rate": 0.03153597955355911, "n_estimators": 8192}                                                                                                                                                                                                        |
|      9 | enet           |                     3.6088 | {"alpha": 0.45383308157593977, "l1_ratio": 0.3527864851859277, "selection": "random"}                                                                                                                                                                                                            |

## Reproducibility

The guarantee is on the **champion**. The leaderboard above is run 1's; the two runs are compared underneath.

| Run | Winner | exposure_weighted_mae | Seconds |
|---|---|---:|---:|
| 1 | histgb | 1.0538 | 62.0 |
| 2 | histgb | 1.0538 | 55.2 |

**Champion reproducible: yes.** Both runs picked `histgb` with the same configuration.

Leaderboard identical across runs: **true** (9/9 learners matched on both score and configuration).

The thread-parallel learners (xgboost, lightgbm, random forest) can reduce floating-point sums in a different order between runs, so a small score drift there is expected. The committed leaderboard above is run 1's; the champion is unaffected.

### Per-learner agreement across the two runs

| estimator | run 1 | run 2 | abs diff | same config and score |
|---|---:|---:|---:|:---:|
| catboost | 2.440093 | 2.440093 | 0.000000 | yes |
| enet | 3.608839 | 3.608839 | 0.000000 | yes |
| extra_tree | 1.088784 | 1.088784 | 0.000000 | yes |
| histgb | 1.053840 | 1.053840 | 0.000000 | yes |
| lgbm | 1.067372 | 1.067372 | 0.000000 | yes |
| rf | 1.168641 | 1.168641 | 0.000000 | yes |
| sgd | 2.384446 | 2.384446 | 0.000000 | yes |
| xgb_limitdepth | 1.101522 | 1.101522 | 0.000000 | yes |
| xgboost | 1.106252 | 1.106252 | 0.000000 | yes |
