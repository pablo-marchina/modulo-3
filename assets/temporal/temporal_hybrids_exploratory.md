# Temporal extension -- exploratory hybrids (development-tuned, validation observed)

Not adoption. Corrected seasonal factor (ratio to the year mean) and V-H2 aggregated shape.

## Development

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| seasonal_ets | +32.01% | +10.88% | 0.97 | +17.28% | +39.00% |
| vh2_aggregate | +29.47% | +14.63% | 0.97 | +19.57% | +37.19% |
| blend_seasonal_ets_w0.5 | +18.52% | +9.18% | 0.96 | +11.95% | +21.65% |
| blend_vh2_w0.5 | +17.50% | +9.42% | 0.96 | +11.27% | +23.23% |
| gated_vh2_q0.5 | +17.25% | +7.62% | 0.98 | +10.79% | +23.26% |
| gated_vh2_q0.75 | +16.40% | +6.03% | 1.00 | +9.57% | +22.55% |
| corrected_seasonal | +4.55% | +0.67% | 0.99 | -1.00% | +8.51% |
| gated_corr_q0.5 | +3.26% | +2.13% | 0.99 | +1.04% | +5.13% |
| blend_corr_w0.5 | +3.23% | +2.24% | 0.97 | +0.79% | +5.11% |
| gated_corr_q0.75 | +2.61% | +0.95% | 1.00 | -0.05% | +4.67% |
| benchmark | +0.00% | +0.00% | nan | +0.00% | +0.00% |

## Validation (observed)

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| seasonal_ets | +49.32% | +27.72% | 0.91 | +33.79% | +59.24% |
| blend_seasonal_ets_w0.5 | +28.92% | +17.71% | 0.88 | +23.38% | +32.86% |
| blend_corr_w0.5 | +13.56% | +14.76% | 0.93 | -1.11% | +24.08% |
| gated_corr_q0.5 | +11.61% | +5.97% | 0.99 | -2.28% | +22.08% |
| gated_corr_q0.75 | +8.52% | +3.06% | 1.00 | -5.48% | +19.40% |
| gated_vh2_q0.75 | +5.39% | +0.99% | 0.99 | +0.80% | +11.27% |
| gated_vh2_q0.5 | +4.41% | +0.06% | 0.97 | -0.82% | +10.44% |
| blend_vh2_w0.5 | +3.55% | -4.79% | 0.95 | -2.31% | +9.78% |
| corrected_seasonal | +0.90% | +14.62% | 0.92 | -21.31% | +21.48% |
| benchmark | +0.00% | +0.00% | nan | +0.00% | +0.00% |
| vh2_aggregate | -8.91% | -18.10% | 0.94 | -25.55% | +6.75% |
