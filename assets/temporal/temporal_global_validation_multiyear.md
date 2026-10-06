# Temporal extension -- global count models (validation, 2025)

Fork A follow-up: global Poisson/seasonal models vs the benchmark. Requires >=2 years to
estimate the month effect; with one year the seasonal models fall back to the benchmark.

| model | WMAE | base WMAE | mean rel. improvement | Poisson deviance | base deviance | win rate (w.) |
|---|---:|---:|---:|---:|---:|---:|
| benchmark | 0.3621 | 0.3621 | +0.00% | 3.2044 | 3.2044 | 0.500 |
| poisson_glm | 0.5033 | 0.3621 | -39.40% | 8.3434 | 3.2044 | 0.294 |
| seasonal_factor | 0.4601 | 0.3621 | -27.44% | 5.9480 | 3.2044 | 0.378 |
| seasonal_naive | 0.5343 | 0.3621 | -47.82% | 19.5495 | 3.2044 | 0.464 |
