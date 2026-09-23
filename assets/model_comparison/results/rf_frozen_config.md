# Random Forest frozen configuration (development-only, #150)

- **model**: `random_forest` (`n_estimators=300`, `random_state=42`)
- **params**: `{"max_depth": null, "min_samples_leaf": 20}`
- **cv_test_mae (development folds)**: 0.9936 ± 0.3979
- **refit train metrics (development folds)**: mae=4.6500, rmse=31.9624, r2=0.0994, exposure_weighted_mae=0.4778, event_count_mae=0.2684, poisson_deviance=11.4985
- **sealed holdout used**: False (boundary re-verified against the split manifest)
