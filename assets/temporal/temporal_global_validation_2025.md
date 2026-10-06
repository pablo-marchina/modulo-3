# Temporal extension -- global count models (validation, 2025)

Fork A follow-up: global Poisson/seasonal models vs the benchmark. Requires >=2 years to
estimate the month effect; with one year the seasonal models fall back to the benchmark.

| model | WMAE | base WMAE | mean rel. improvement | Poisson deviance | base deviance | win rate (w.) |
|---|---:|---:|---:|---:|---:|---:|
| benchmark | 0.2907 | 0.2907 | +0.00% | 3.8283 | 3.8283 | 0.500 |
| poisson_glm | 0.2907 | 0.2907 | +0.00% | 3.8283 | 3.8283 | 0.500 |
| seasonal_factor | 0.2907 | 0.2907 | +0.00% | 3.8283 | 3.8283 | 0.500 |

## Per window (relative WMAE improvement)

A mean hides instability: show every window. With 2-3 windows the series-only bootstrap CI
**understates** uncertainty (shared time shocks are not resampled).

| model | window | relative improvement | delta Poisson deviance | win rate (w.) |
|---|---|---:|---:|---:|
| benchmark | 202509 | +0.00% | +0.000 | 0.500 |
| benchmark | 202510 | +0.00% | +0.000 | 0.500 |
| benchmark | 202511 | +0.00% | +0.000 | 0.500 |
| poisson_glm | 202509 | +0.00% | +0.000 | 0.500 |
| poisson_glm | 202510 | +0.00% | +0.000 | 0.500 |
| poisson_glm | 202511 | +0.00% | +0.000 | 0.500 |
| seasonal_factor | 202509 | +0.00% | +0.000 | 0.500 |
| seasonal_factor | 202510 | +0.00% | +0.000 | 0.500 |
| seasonal_factor | 202511 | +0.00% | +0.000 | 0.500 |
