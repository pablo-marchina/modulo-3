# Honest out-of-sample test of V6 -- 2022

Pre-registered V6 (seasonally-adjusted level-ETS, alpha=0.3), evaluated on years **never used**
to design the model, expanding-origin, no tuning. Benchmark = official exposure-weighted rate.

- Scored months: 8 (years 2022); series-observations: 3000
- **Pooled relative WMAE: +8.90%**
- Unweighted per-series relative: +8.24%
- Gain concentration (top 5%): 0.82
- Cluster bootstrap CI (95%): +4.41% .. +13.83%
- Drop top 5% heaviest series: +9.01%

## Error metrics (out-of-sample)

| metric | official benchmark | V6 | change |
|---|---:|---:|---:|
| WMAE (exposure-weighted) | 0.1983 | 0.1807 | +8.90% |
| MAE (per series) | 0.4327 | 0.3970 | +8.24% |
| RMSE | 1.7009 | 1.5326 | +9.89% |
| R^2 | 0.9723 | 0.9775 | +0.0052 |
| Poisson deviance (counts) | 1.7756 | 1.5883 | +10.55% |

## By calendar month

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| 05 | 0.2229 | 0.2252 | -1.01% | 2.0229 | 2.0269 | -0.20% |
| 06 | 0.2039 | 0.1476 | +27.60% | 1.5705 | 1.1844 | +24.59% |
| 07 | 0.2071 | 0.1921 | +7.26% | 1.6561 | 1.4580 | +11.96% |
| 08 | 0.2032 | 0.1945 | +4.27% | 2.3078 | 2.1688 | +6.02% |
| 09 | 0.1139 | 0.1147 | -0.70% | 1.1737 | 1.1631 | +0.90% |
| 10 | 0.2249 | 0.2646 | -17.65% | 1.8720 | 1.9854 | -6.06% |
| 11 | 0.1892 | 0.1753 | +7.35% | 1.6564 | 1.3418 | +18.99% |
| 12 | 0.2217 | 0.1316 | +40.65% | 1.9387 | 1.3657 | +29.55% |

## By service

| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |
|---|---:|---:|---:|---:|---:|---:|
| biopsy_diagnostic | 0.0346 | 0.0289 | +16.49% | 1.1782 | 1.0250 | +13.01% |
| breast_imaging | 0.9142 | 0.8318 | +9.01% | 4.9809 | 4.1404 | +16.87% |
| hormonal_targeted_therapy | 0.0126 | 0.0117 | +7.08% | 0.8672 | 0.7962 | +8.19% |
| other_procedural | 0.0073 | 0.0072 | +1.89% | 0.8162 | 0.8698 | -6.57% |
| radiotherapy | 0.0230 | 0.0239 | -3.69% | 1.0356 | 1.1101 | -7.20% |

## Windows improved: 5/8

| window | pooled rel. |
|---|---:|
| 202205 | -1.01% |
| 202206 | +27.60% |
| 202207 | +7.26% |
| 202208 | +4.27% |
| 202209 | -0.70% |
| 202210 | -17.65% |
| 202211 | +7.35% |
| 202212 | +40.65% |
