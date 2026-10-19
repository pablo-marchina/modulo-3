# Temporal extension -- Pre-registration Addendum 05

Committed and tagged `addendum-05-frozen` **before the clean-final run**. Machine-readable:
`config/temporal_addendum_05.json`. It registers **V8**, which fixes the gap in V7 (fixed shrinkage)
without changing V6.

## The gap in V7 and the fix
V7 used a **fixed** shrinkage `lambda = 0.5` (chosen on discovery overall). On the 2022 retro that
over-shrank: it kept the pooled gain but **lost the unweighted metric** (+6.29% vs V6 +8.24%).

Splitting discovery by prior-year count shows why:

| target year | prior years | best `lambda` | V6 (1.0) | 0.5 | 0.75 |
|---|---|---:|---:|---:|---:|
| 2024 | 1 | ~0.75 | +34.5% / +14.1% | +31.8% / +14.1% | +33.8% / +14.7% |
| 2025 | 2 | ~0.5 | +31.2% / +4.9% | +40.5% / +13.3% | +36.0% / +9.5% |

So the shrinkage should **depend on how many prior years** the factor is estimated from.

## V8 (registered finalist)
**V8 = V6 with `lambda(n_prior) = 0.75` when at most one prior year exists for the target month, else
`0.5`.** (`alpha = 0.3`; factor = mean over prior years of `rate(service, month)/rate(service, that
year)`, prior years only, December 2025 excluded.)

| metric | discovery (2024-2025) | 2022 retro |
|---|---:|---:|
| V6 (lambda=1) | +34.62% / +15.46% | +8.90% / +8.24% |
| V7 (lambda=0.5) | +34.23% / +16.12% | +8.89% / +6.29% |
| **V8 (rule)** | **+35.22% / +16.39%** | **+10.95% / +8.33%** |

V8 **dominates V6 and V7 on both** the pooled and the unweighted metric; the 2022 bootstrap CI is
**[+7.11%, +15.10%]**, the strongest of the three, with concentration 0.84.

## Caveats
- The `lambda` rule is derived on **discovery** (2024/2025); the 2022 retro is **seen**, so only the
  **2026 clean final** is honest for V8. V6 remains the primary candidate; V8 is added as the leading
  improvement; V7 stays on record.
- The factor still uses prior years only; for 2026 December, use 2023-2024 (2025 December is BURNED).

## Rules
Gate before the final: `> 2%` in `>= 2/3` of the observed validation windows. Adoption on the clean
final: CI lower bound `>= 1%`, win rate `>= 0.50` both, gain concentration `<= 0.73`, improvement in
`>= 2 of 3` windows, same sign on the final. If the gate fails, outcome B stands.
