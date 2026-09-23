# Sealed-holdout evidence available in assembly base `5b51b91`

The following values are copied from the already-executed outputs embedded in `notebooks/7_model_comparison.ipynb` at assembly base `5b51b91`. They are **not recomputed by this release-candidate task**.

| Evidence | Exposure-weighted MAE on sealed holdout | Scope |
|---|---:|---|
| Stratified-rate benchmark | 0.8088 | Read-only scoring of the benchmark on 4,045 sealed-holdout rows. |
| Poisson Regression final model | 0.7764 | Read-only scoring of the existing #152 final Poisson fit. |

This is a **partial holdout snapshot**, not a final cross-candidate holdout comparison. The export does not contain sealed-holdout results for every frozen challenger, so this table must not be used to infer a final winner or revise development-time model selection.
