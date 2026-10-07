# Temporal extension -- robustness of `average_benchmark_autoets` vs the benchmark (multiyear)

Rows: 720 across 360 series and 2 windows.

- Pooled relative WMAE improvement: **+8.51%**
- Unweighted (per-series mean) relative improvement: **-3.74%**
- Gain concentration (top 5% of series): 0.98
- Drop top 1% heaviest series: **+8.35%**
- Drop top 5% heaviest series: **+3.71%**

## Cluster bootstrap over series

- Improvement: +8.31% (CI 95%: +0.82% .. +18.09%)

## By window

| window | relative improvement |
|---|---:|
| 202411 | +43.08% |
| 202412 | -25.20% |

## By service

| service | relative improvement |
|---|---:|
| biopsy_diagnostic | +0.68% |
| breast_imaging | +7.33% |
| hormonal_targeted_therapy | +39.00% |
| other_procedural | +1.84% |
| radiotherapy | +8.72% |

## By calendar month

| month | relative improvement |
|---|---:|
| 11 | +43.08% |
| 12 | -25.20% |
