# Temporal extension -- exploratory hybrids (development-tuned, validation observed)

Not adoption. Corrected seasonal factor (ratio to the year mean) and V-H2 aggregated shape.

## Development

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| vh2_aggregate | +29.58% | +14.69% | 0.97 | +19.61% | +37.33% |
| blend_vh2_w0.5 | +17.50% | +9.43% | 0.96 | +11.24% | +23.23% |
| gated_vh2_q0.5 | +17.25% | +7.62% | 0.98 | +10.79% | +23.28% |
| gated_vh2_q0.75 | +16.39% | +6.03% | 1.00 | +9.56% | +22.57% |
| corrected_seasonal | +4.54% | +0.66% | 0.99 | -1.05% | +8.51% |
| gated_corr_q0.5 | +3.26% | +2.13% | 0.99 | +1.01% | +5.15% |
| blend_corr_w0.5 | +3.23% | +2.23% | 0.97 | +0.77% | +5.12% |
| gated_corr_q0.75 | +2.61% | +0.95% | 1.00 | -0.08% | +4.68% |
| benchmark | +0.00% | +0.00% | nan | +0.00% | +0.00% |

## Validation (observed)

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| blend_corr_w0.5 | +13.28% | +14.62% | 0.93 | -1.26% | +23.86% |
| gated_corr_q0.5 | +11.34% | +5.86% | 0.99 | -2.42% | +21.88% |
| gated_corr_q0.75 | +8.26% | +2.95% | 1.00 | -5.77% | +19.13% |
| gated_vh2_q0.75 | +5.39% | +0.99% | 0.99 | +0.79% | +11.30% |
| gated_vh2_q0.5 | +4.39% | +0.03% | 0.97 | -0.88% | +10.49% |
| blend_vh2_w0.5 | +3.54% | -4.84% | 0.95 | -2.37% | +9.82% |
| corrected_seasonal | +0.44% | +14.38% | 0.92 | -21.68% | +20.93% |
| benchmark | +0.00% | +0.00% | nan | +0.00% | +0.00% |
| vh2_aggregate | -8.47% | -18.00% | 0.94 | -24.73% | +7.01% |
