# Honest out-of-sample test of V6 -- 2022

Pre-registered V6 (seasonally-adjusted level-ETS, alpha=0.3), evaluated on years **never used**
to design the model, expanding-origin, no tuning. Benchmark = official exposure-weighted rate.

- Scored months: 8 (years 2022); series-observations: 3000
- **Pooled relative WMAE: +8.89%**
- Unweighted per-series relative: +6.29%
- Gain concentration (top 5%): 0.83
- Cluster bootstrap CI (95%): +5.90% .. +11.86%
- Drop top 5% heaviest series: +8.61%

## Error metrics (out-of-sample)

| metric | official benchmark | V6 | change |
|---|---:|---:|---:|
| WMAE (exposure-weighted) | 0.1983 | 0.1807 | +8.89% |
| MAE (per series) | 0.4327 | 0.4055 | +6.29% |
| RMSE | 1.7009 | 1.5807 | +7.07% |
| R^2 | 0.9723 | 0.9761 | +0.0038 |
| Poisson deviance (counts) | 1.7756 | 1.6043 | +9.65% |

## By calendar month

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| 05 | 0.2229 | 0.2304 | -3.33% | 2.0229 | 2.0490 | -1.29% |
| 06 | 0.2039 | 0.1655 | +18.87% | 1.5705 | 1.2582 | +19.89% |
| 07 | 0.2071 | 0.1918 | +7.39% | 1.6561 | 1.4383 | +13.15% |
| 08 | 0.2032 | 0.1946 | +4.23% | 2.3078 | 2.1761 | +5.70% |
| 09 | 0.1139 | 0.1172 | -2.95% | 1.1737 | 1.1668 | +0.59% |
| 10 | 0.2249 | 0.2475 | -10.04% | 1.8720 | 1.9752 | -5.51% |
| 11 | 0.1892 | 0.1743 | +7.86% | 1.6564 | 1.3950 | +15.78% |
| 12 | 0.2217 | 0.1249 | +43.67% | 1.9387 | 1.3633 | +29.68% |

## By service

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| biopsy_diagnostic | 0.0346 | 0.0295 | +14.78% | 1.1782 | 1.0231 | +13.16% |
| breast_imaging | 0.9142 | 0.8320 | +9.00% | 4.9809 | 4.2499 | +14.68% |
| hormonal_targeted_therapy | 0.0126 | 0.0116 | +7.88% | 0.8672 | 0.7886 | +9.06% |
| other_procedural | 0.0073 | 0.0072 | +1.44% | 0.8162 | 0.8610 | -5.49% |
| radiotherapy | 0.0230 | 0.0233 | -1.33% | 1.0356 | 1.0987 | -6.10% |

## Windows improved: 5/8

| window | pooled rel. |
|---|---:|
| 202205 | -3.33% |
| 202206 | +18.87% |
| 202207 | +7.39% |
| 202208 | +4.23% |
| 202209 | -2.95% |
| 202210 | -10.04% |
| 202211 | +7.86% |
| 202212 | +43.67% |
