# Temporal extension -- audit summary (A.1-A.6 + Part B/C)

Short summary of the audit of `documents/extras/temporal/*.md`. Full detail in
`temporal_audit_a1_a6.md`; the frozen pre-registration is `temporal_addendum_01.md`.

## Verified
- **A.1 -- 202512 was read.** Never *scored* by the temporal models, but read by the 2025 seasonality
  scan (#179, all twelve months), the E0 diagnostics and the report hash. **December 2025 is BURNED**
  for the December hypothesis; a clean final must be after 202512 (2026).
- **A.2 -- immaturity is plausible, not measurable.** Raw TISS has no submission/processing date;
  December is low in 2023 and 2024 (reproducible), but the 2025 November/December values are lower
  than both years and far more recently published, so they are likely partly incomplete.
- **A.4 -- the `seasonal_factor` November loss (-53.5%) is an estimator flaw**, not a code bug: the
  month index pools years with different levels and volatile low-count services (hormonal index
  0.359). Regression test added.
- **A.6 -- the 17.85 observed-to-noise ratio is defined** (seasonality.py) but contaminated by 202512.

## Refuted
- **A.3 -- "~1.1% intermittent" was wrong.** That figure is the **lumpy** quadrant; the true
  intermittent share at the series grain is **58%** of the non-all-zero series. Croston/TSB were
  excluded on a mislabel and are **reopened**.
- **A.4 -- the "indexing/offset bug" suspicion is refuted** (no NaN/zero/misalignment); the issue is
  the estimator.

## Changed
- Corrected **202512 wording** and removed the "reserve December 2025" suggestion in
  `temporal_outcomes_deviations.md` (deviations 2, 4-7), `README.md`, `temporal_report_2025.md`,
  `temporal_multiyear_results.md`, `temporal_multiyear_plan.md`, `temporal_ensemble_verdict.md`.
- `diagnostics.py` now reports the four Syntetos-Boylan quadrants; E0 regenerated.
- Global validation reports now carry **per-window** tables; docs note that the series bootstrap
  understates uncertainty with 2-3 windows and that `X = 0.0` (v3, untouched) is weak.
- New **pre-registration Addendum 01** (`config/temporal_addendum_01.json`, `temporal_addendum_01.md`)
  with tag **`addendum-01-frozen`**, created before any candidate run. H1 = restricted level-only ETS;
  finalists H1, V2 (shrinkage blend), V5 (December overlay, 2023-2024 only); baselines benchmark,
  trailing mean k=3,6,12, naive, 50/50.
- **Part C** exploratory (development only): bounded level estimation beats the benchmark by ~15% on
  development, extreme alphas lose -- consistent with the variance rationale, adoption-disqualifying.

## PENDING
- **Clean final (2026): PENDING.** The 2026 TISS archives are not yet published (2026 census 01-03
  exist; TISS 404). Build and lock them before any final run; never substitute a seen month.
- **No candidate has been run under Addendum 01**; no adoption decision exists.
- All work is local: 3 audit/addendum/Part C commits + tags, **nothing pushed, no MR**.

## Combination (exploratory, post-hoc)
`assets/temporal/temporal_combination_exploratory.md` (`pixi run temporal-combination`): combining the
benchmark with a **restricted level-ETS** (alpha=0.3) via `w*benchmark + (1-w)*ets` or the shrinkage
form. On **development** the blends gain strongly (w=0.5: +18.2% pooled, +9.2% unweighted). On the
**weakly contaminated validation** (2024-11/12) the blends are only mildly positive on the pooled
metric (w=0.5: +4.5%) but **still negative/marginal unweighted** (-3.0%), **concentrated** (0.95) and
the CI spans zero. So a blend beats default AutoETS on validation (-9.2%) and is the least-bad
candidate, but it is **not yet a robust gain** --- this is what finalist **V2** is pre-registered to
test on the clean final.

## Combination hypothesis -- iterative result (exploratory)
`assets/temporal/temporal_combination_search.md` (`pixi run temporal-combination-search`). The ETS
loses alone; in combination it improves, and the improvements learned from the diagnostics:

| iteration | candidate (validation 2024-11/12) | pooled | unweighted | concentration |
|---|---|---:|---:|---:|
| 0 | AutoETS alone | -9.2% | -- | 0.98 |
| 1 | global blend w=0.5 | +4.5% | -3.0% | 0.95 |
| 2 | gate ETS to the heaviest series, blend | +6.8% | +1.2% | 0.986 |
| 3 | smooth reliability ramp (tm3, w=0.7) | +6.7% | +1.0% | 0.96 |

Direction that worked: the ETS helps the **heavy, smooth** series (pooled) and hurts the many **small,
sparse** ones (unweighted), so **gating/ramping the ETS to reliable series** turns a losing ETS into a
positive pooled **and** unweighted signal on the seen validation (best CIs have a lower bound > 0).

**Hard limit -- the adoption rule is near-infeasible.** The top 5% of series (18) carry **46.1% of the
exposure weight**, so the minimum possible gain concentration for a *uniform* improvement is ~0.46.
The pre-registered `C <= 0.5` therefore only admits an almost perfectly uniform gain; every real
candidate sits at 0.96-0.99. Recommendation: recalibrate `C` (relative to the uniform floor, or in
event-count terms) in a new **Addendum 02**, and pre-register the **gated/ramped blend** as the
combination to test on the clean final. All of this is exploratory; nothing is adopted and the clean
final (2026) remains PENDING.

## B -- improved hybrids (development-tuned; validation observed)
`assets/temporal/temporal_hybrids_exploratory.md` (`pixi run temporal-hybrids`). Fixing the audit A.4
flaw with a **ratio-to-the-year-mean** seasonal factor and adding a **V-H2** aggregated temporal
shape, on the seen validation:

| candidate | pooled | unweighted | concentration |
|---|---:|---:|---:|
| corrected seasonal alone | +0.4% | **+14.4%** | **0.924** |
| blend (benchmark + corrected seasonal) | **+13.3%** | **+14.6%** | 0.930 |
| gated V-H2 (q0.75) | +5.4% | +1.0% | 0.989 |
| V-H2 aggregated alone | -8.5% | -18.0% | 0.942 |

The corrected seasonal factor has by far the **lowest concentration** and a **broad** (unweighted)
gain, which is the direction needed; the V-H2 aggregate alone overfits development. This motivates
**Addendum 02**, which recalibrates the concentration rule and pre-registers **V5** (corrected
seasonal overlay) and **V2** (gated/ramped blend) alongside H1.

## Seasonality fix (Addendum 03)
The ETS gap is the December drop: a plain level estimator tracks the autumn level (Nov +47%, Dec
-70%). Deseasonalizing with a pooled ratio-to-year-mean month factor before the level-ETS and
reseasonalizing fixes it: on the seen validation `seasonal_ets` gives pooled **+49.3%**, unweighted
**+27.7%**, concentration 0.906, CI [+33.8%, +59.2%], both windows positive. Pre-registered as **V6**
in `temporal_addendum_03.md` (tag `addendum-03-frozen`); the clean final (2026) decides.

## V6/V7 status (Addendum 04)
- **V6 registered** (primary): honest out-of-sample 2022 pooled +8.90%, unweighted +8.24%, CI
  [+4.41%,+13.83%], December +40.7%.
- **V7 = V6 + factor shrinkage (lambda=0.5, derived on discovery)**: discovery pooled +35.2% /
  unweighted +13.8% (better than V6). On the 2022 **retro** it is a wash on the pooled metric (+8.89%)
  and lower on the unweighted (+6.29%), with a **tighter CI** ([+5.90%,+11.86%]) — it reduces variance
  rather than adding out-of-sample gain. V6 stays primary; V7 is a secondary finalist.
- Refuted on discovery: reliability guard/eligibility, median level, benchmark blend.
- The 2026 clean final decides.

## V8 (Addendum 05) -- V7 gap fixed
V7's fixed shrinkage (0.5) over-shrank on 2022. Deriving lambda by prior-year count from discovery
(2024 with 1 prior year -> ~0.75; 2025 with 2 -> ~0.5) gives **V8**: `lambda(n) = 0.75 if n<=1 else
0.5`. V8 dominates V6 and V7 on **both** discovery (+36.4%/+14.2%) and the **2022 retro**
(+10.95%/+8.33%, CI [+7.11%,+15.10%], conc 0.84). Registered in `temporal_addendum_05.md` (tag
`addendum-05-frozen`); 2022 is seen, so the 2026 clean final decides.
