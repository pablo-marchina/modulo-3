# Temporal extension -- exploratory combination diagnostic

**Post-hoc and exploratory; cannot support adoption.** Level-only ETS (alpha=0.3) combined with
the benchmark. Development = 2023-01..2024-10; validation = 2024-11/12 (weakly contaminated).

## development

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| level_ets | +32.19% | +13.85% | 0.96 | +20.15% | +38.43% |
| blend_w0.25 | +25.97% | +12.35% | 0.96 | +16.98% | +30.22% |
| blend_w0.5 | +18.08% | +9.17% | 0.95 | +12.04% | +20.71% |
| blend_w0.75 | +9.32% | +4.96% | 0.95 | +6.29% | +10.59% |
| shrink_l0.25 | +9.32% | +4.96% | 0.95 | +6.29% | +10.59% |
| shrink_l0.5 | +18.08% | +9.17% | 0.95 | +12.04% | +20.71% |
| shrink_l0.75 | +25.97% | +12.35% | 0.96 | +16.98% | +30.22% |

## validation

| candidate | pooled | unweighted | concentration | CI low | CI high |
|---|---:|---:|---:|---:|---:|
| level_ets | -2.09% | -11.60% | 0.92 | -8.52% | +4.50% |
| blend_w0.25 | +3.94% | -6.71% | 0.94 | -3.82% | +11.57% |
| blend_w0.5 | +4.50% | -2.99% | 0.95 | -1.58% | +11.81% |
| blend_w0.75 | +4.18% | -0.50% | 0.96 | -0.29% | +10.35% |
| shrink_l0.25 | +4.18% | -0.50% | 0.96 | -0.29% | +10.35% |
| shrink_l0.5 | +4.50% | -2.99% | 0.95 | -1.58% | +11.81% |
| shrink_l0.75 | +3.94% | -6.71% | 0.94 | -3.82% | +11.57% |
