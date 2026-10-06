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

## By calendar month

| month | pooled rel. |
|---|---:|
| 05 | -1.01% |
| 06 | +27.60% |
| 07 | +7.26% |
| 08 | +4.27% |
| 09 | -0.70% |
| 10 | -17.65% |
| 11 | +7.35% |
| 12 | +40.65% |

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
