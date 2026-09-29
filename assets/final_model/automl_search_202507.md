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

`histgb` with `{"l2_regularization": 126.12571893717568, "learning_rate": 0.3206465064026392, "log_max_bin": 5, "max_iter": 49, "max_leaves": 925, "min_samples_leaf": 33, "n_estimators": 49}`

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

| Run | Winner | exposure_weighted_mae | Seconds |
|---|---|---:|---:|
| 1 | histgb | 1.0538 | 68.1 |
| 2 | histgb | 1.0538 | 72.5 |

The search ran twice and picked the same winner and configuration both times.
