# Random Forest frozen configuration (development-only, #150)

- **model**: `random_forest` (`n_estimators=300`, `random_state=42`)
- **params**: `{"max_depth": null, "min_samples_leaf": 20}`
- **cv_test_mae (development folds)**: 1.3503 ± 0.3865
- **refit train metrics (development folds)**: mae=4.7067, rmse=32.3433, r2=0.0778, exposure_weighted_mae=0.7651, event_count_mae=0.4298, poisson_deviance=12.2636
- **sealed holdout used**: False (boundary re-verified against the split manifest)
