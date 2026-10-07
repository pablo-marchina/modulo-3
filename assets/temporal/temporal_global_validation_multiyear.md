# Temporal extension -- global count models (validation, multiyear)

Fork A follow-up: global Poisson/seasonal models vs the benchmark. Requires >=2 years to
estimate the month effect; with one year the seasonal models fall back to the benchmark.

| model | WMAE | base WMAE | mean rel. improvement | Poisson deviance | base deviance | win rate (w.) |
|---|---:|---:|---:|---:|---:|---:|
| benchmark | 0.3621 | 0.3621 | +0.00% | 3.2044 | 3.2044 | 0.500 |
| poisson_glm | 0.5033 | 0.3621 | -39.40% | 8.3434 | 3.2044 | 0.294 |
| seasonal_factor | 0.4601 | 0.3621 | -27.44% | 5.9480 | 3.2044 | 0.378 |
| seasonal_naive | 0.5343 | 0.3621 | -47.82% | 19.5495 | 3.2044 | 0.464 |

## Per window (relative WMAE improvement)

A mean hides instability: show every window. With 2-3 windows the series-only bootstrap CI
**understates** uncertainty (shared time shocks are not resampled).

| model | window | relative improvement | delta Poisson deviance | win rate (w.) |
|---|---|---:|---:|---:|
| benchmark | 202411 | +0.00% | +0.000 | 0.500 |
| benchmark | 202412 | +0.00% | +0.000 | 0.500 |
| poisson_glm | 202411 | -67.59% | -6.337 | 0.263 |
| poisson_glm | 202412 | -11.22% | -3.941 | 0.325 |
| seasonal_factor | 202411 | -53.51% | -3.497 | 0.305 |
| seasonal_factor | 202412 | -1.38% | -1.990 | 0.451 |
| seasonal_naive | 202411 | -65.50% | -21.093 | 0.439 |
| seasonal_naive | 202412 | -30.13% | -11.598 | 0.490 |
