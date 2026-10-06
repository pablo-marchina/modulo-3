# Honest out-of-sample test of V6 -- 2022

Pre-registered V6 (seasonally-adjusted level-ETS, alpha=0.3), evaluated on years **never used**
to design the model, expanding-origin, no tuning. Benchmark = official exposure-weighted rate.

- Scored months: 8 (years 2022); series-observations: 3000
- **Pooled relative WMAE: +10.95%**
- Unweighted per-series relative: +8.33%
- Gain concentration (top 5%): 0.84
- Cluster bootstrap CI (95%): +7.11% .. +15.10%
- Drop top 5% heaviest series: +10.69%

## Error metrics (out-of-sample)

| metric | official benchmark | V6 | change |
|---|---:|---:|---:|
| WMAE (exposure-weighted) | 0.1983 | 0.1766 | +10.95% |
| MAE (per series) | 0.4327 | 0.3966 | +8.33% |
| RMSE | 1.7009 | 1.5465 | +9.08% |
| R^2 | 0.9723 | 0.9771 | +0.0048 |
| Poisson deviance (counts) | 1.7756 | 1.5820 | +10.90% |

## By calendar month

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| 05 | 0.2229 | 0.2278 | -2.17% | 2.0229 | 2.0362 | -0.66% |
| 06 | 0.2039 | 0.1564 | +23.29% | 1.5705 | 1.2168 | +22.52% |
| 07 | 0.2071 | 0.1920 | +7.32% | 1.6561 | 1.4476 | +12.59% |
| 08 | 0.2032 | 0.1945 | +4.26% | 2.3078 | 2.1700 | +5.97% |
| 09 | 0.1139 | 0.1160 | -1.82% | 1.1737 | 1.1639 | +0.83% |
| 10 | 0.2249 | 0.2551 | -13.44% | 1.8720 | 1.9713 | -5.30% |
| 11 | 0.1892 | 0.1735 | +8.26% | 1.6564 | 1.3560 | +18.14% |
| 12 | 0.2217 | 0.0982 | +55.71% | 1.9387 | 1.2818 | +33.88% |

## By service

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| biopsy_diagnostic | 0.0346 | 0.0291 | +15.89% | 1.1782 | 1.0221 | +13.25% |
| breast_imaging | 0.9142 | 0.8116 | +11.22% | 4.9809 | 4.1289 | +17.11% |
| hormonal_targeted_therapy | 0.0126 | 0.0116 | +7.57% | 0.8672 | 0.7918 | +8.69% |
| other_procedural | 0.0073 | 0.0072 | +1.74% | 0.8162 | 0.8639 | -5.85% |
| radiotherapy | 0.0230 | 0.0236 | -2.49% | 1.0356 | 1.1033 | -6.53% |

## Windows improved: 5/8

| window | pooled rel. |
|---|---:|
| 202205 | -2.17% |
| 202206 | +23.29% |
| 202207 | +7.32% |
| 202208 | +4.26% |
| 202209 | -1.82% |
| 202210 | -13.44% |
| 202211 | +8.26% |
| 202212 | +55.71% |
