# Random Forest frozen configuration (development-only, #150)

- **model**: `random_forest` (`n_estimators=300`, `random_state=42`)
- **params**: `{"max_depth": null, "min_samples_leaf": 20}`
- **cv_test_mae (development folds)**: 1.4144 ± 0.4122
- **refit train metrics (development folds)**: mae=4.7190, rmse=32.4092, r2=0.0783, exposure_weighted_mae=0.7623, event_count_mae=0.4285, poisson_deviance=12.3108
- **sealed holdout used**: False (boundary re-verified against the split manifest)
