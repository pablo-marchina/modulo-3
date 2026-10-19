# Temporal extension -- TAPI compliance

The temporal candidates (V6/V7/V8) are **classical** and do not breach the project's methodological
boundary (the TAPI). This records the exact clauses and the mapping.

## The rule
- `documents/documentation.md:28`: "Train a supervised, **classical Machine Learning** model
  (Regression, Decision Tree, or Random Forest, **explicitly excluding deep learning**) ...".
- `documents/documentation.md:45`: the automatic search "is restricted to classical learners
  (no deep learning)".
- `mission-comparison-autoetl-arima.md:329` (plan v3, section 16): out of scope = "Global
  machine-learning models (e.g. boosting) and deep learning" and exogenous covariates.

## Mapping of the candidates
| candidate | family | TAPI |
|---|---|---|
| V6 | level-only ETS (simple exponential smoothing) + pooled monthly seasonal ratio | classical statistical; **no DL** |
| V7 | V6 with a fixed shrinkage of the seasonal factor | classical |
| V8 | V6 with a reliability-weighted shrinkage | classical |
| (benchmark) | stratified-rate table | classical, interpretable reference |
| (explored) | Poisson GLM with month/stratum effects | classical |
| (explored) | hierarchical top-down (V-H2), MinT reconciliation | classical |

No candidate uses a neural network, deep learning, or an exogenous covariate. The seasonal factor is
a ratio of pooled rates over prior years; the level is an exponential-smoothing recursion. Both are
closed-form and auditable.

## Notes
- ETS is a classical **statistical** forecasting method rather than an ML estimator. It operates as an
  overlay on the interpretable stratified rate (`improved_rate = benchmark_rate x seasonal_factor`),
  so the final model stays the transparent stratified table multiplied by a documented monthly index.
- Everything runs on the public ANS census + TISS aggregates at the `municipality x service x age x
  sex` grain; no partner-confidential field is used, so the privacy boundary is unaffected.
