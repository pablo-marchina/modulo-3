# Temporal extension -- exploratory development diagnostic (Part C)

**Post-hoc and exploratory. Development windows only; no validation/final data; cannot support
adoption.** Trailing means (k = 3, 6, 12) and level-only ETS (alpha grid) vs the benchmark.

| model | windows | WMAE | base WMAE | mean rel. improvement | mean unweighted MAE |
|---|---:|---:|---:|---:|---:|
| benchmark | 21 | 0.3282 | 0.3282 | +0.00% | 0.5970 |
| ses_alpha_0.05 | 21 | 0.3649 | 0.3282 | -25.02% | 0.6763 |
| ses_alpha_0.1 | 21 | 0.3265 | 0.3282 | -9.40% | 0.6179 |
| ses_alpha_0.2 | 21 | 0.2807 | 0.3282 | +7.22% | 0.5643 |
| ses_alpha_0.3 | 21 | 0.2576 | 0.3282 | +14.10% | 0.5431 |
| ses_alpha_0.5 | 21 | 0.2454 | 0.3282 | +14.89% | 0.5421 |
| ses_alpha_0.7 | 21 | 0.2568 | 0.3282 | +8.45% | 0.5647 |
| ses_alpha_0.9 | 21 | 0.2738 | 0.3282 | -0.26% | 0.5975 |
| trailing_mean_k12 | 10 | 0.4080 | 0.4362 | +6.00% | 0.6022 |
| trailing_mean_k3 | 19 | 0.2408 | 0.3249 | +15.68% | 0.5378 |
| trailing_mean_k6 | 16 | 0.2807 | 0.3562 | +14.97% | 0.5849 |
