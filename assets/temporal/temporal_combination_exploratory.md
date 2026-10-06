# Temporal extension -- exploratory combination diagnostic

**Post-hoc and exploratory; cannot support adoption.** Level-only ETS (alpha=0.3) combined with
the benchmark. Development = 2023-01..2024-10; validation = 2024-11/12 (weakly contaminated).

## development

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| level_ets | +32.29% | +13.90% | 0.96 | +20.32% | +38.49% |
| blend_w0.25 | +26.05% | +12.40% | 0.96 | +17.07% | +30.27% |
| blend_w0.5 | +18.15% | +9.21% | 0.95 | +12.12% | +20.74% |
| blend_w0.75 | +9.35% | +4.98% | 0.95 | +6.33% | +10.64% |
| shrink_l0.25 | +9.35% | +4.98% | 0.95 | +6.33% | +10.64% |
| shrink_l0.5 | +18.15% | +9.21% | 0.95 | +12.12% | +20.74% |
| shrink_l0.75 | +26.05% | +12.40% | 0.96 | +17.07% | +30.27% |

## validation

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| level_ets | -2.07% | -11.63% | 0.92 | -8.55% | +4.59% |
| blend_w0.25 | +3.96% | -6.74% | 0.94 | -3.85% | +11.66% |
| blend_w0.5 | +4.52% | -3.01% | 0.95 | -1.61% | +11.87% |
| blend_w0.75 | +4.20% | -0.50% | 0.96 | -0.29% | +10.39% |
| shrink_l0.25 | +4.20% | -0.50% | 0.96 | -0.29% | +10.39% |
| shrink_l0.5 | +4.52% | -3.01% | 0.95 | -1.61% | +11.87% |
| shrink_l0.75 | +3.96% | -6.74% | 0.94 | -3.85% | +11.66% |
