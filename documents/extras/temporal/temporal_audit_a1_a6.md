# Temporal extension -- audit A.1-A.6

Findings of the audit of `documents/extras/temporal/*.md`. Each item is marked verified, refuted or a
finding, with the evidence (file/command/numbers).

## A.1 [VERIFY] -- was 202512 read? VERIFIED YES; 202512 is BURNED
`202512` was **never scored** by the temporal models (E1/E2/global evaluate only dev/val), but it
**was read** by three code paths:
- **Seasonality scan (#179)** `src/final_model/seasonality.py`: `SEASONALITY_MONTHS =
  config.SEASONALITY_MONTHS` = the twelve 2025 months (`src/final_model/config.py:27`); the committed
  `assets/final_model/seasonality_2025.json` lists months `202501..202512` and the breast_imaging
  `observed_to_noise_sd_ratio` is computed over `n_months = 12`. This is where the breast_imaging
  December-2025 index **0.689** and the "17.85" ratio come from.
- **E0 diagnostics** `src/temporal/diagnostics.py` / `panel.load_panel` (`PANEL_REL =
  data/interim/panel_2025/...`, all 12 months) load 202512.
- **Report** `src/temporal/report.py` hashes the final slice
  (`partition_hash(panel, protocol.final_months)`); the sha256 is in
  `assets/temporal/temporal_partition_hashes_2025.json`.

**Consequence:** December 2025 is **BURNED** for the December hypothesis. The docs' "never read or
scored" wording was corrected in `temporal_outcomes_deviations.md` (deviation 2), `README.md`,
`temporal_report_2025.md`, `temporal_multiyear_results.md`, `temporal_multiyear_plan.md` and
`temporal_ensemble_verdict.md`. The suggestion that December 2025 could be a reserved final was
removed; a clean final must be **after 202512 (2026)**.

## A.2 [VERIFY] -- target immaturity / IBNR. FINDING: plausible, not measurable
- The raw TISS carries only `DT_REALIZACAO` (procedure month) in both 2023 and 2025 (checked the zip
  members), with no submission/processing date, so completeness per reference month **cannot be
  measured** from the data.
- Rate by reference month (rate / year mean), 2023 vs 2024: **December is consistently low** for the
  high-count services (breast 0.75/0.78, biopsy 0.93/0.76, radiotherapy 0.95/0.70), while **November
  is not** (breast 0.96/1.08). The 2025 values (Nov 0.836, Dec 0.689) are **lower than both years**.
- All raw files were downloaded in one batch (env date 2026), so 2025-11/12 have had far less ANS
  revision time than 2023/2024 months. A recent-publication incompleteness (IBNR) could explain part
  of the extra 2025 low, and the data cannot separate it.

Conclusion: the **reproducible** December low is 2023-2024; the 2025 low is not trustworthy and the
December-2025 slice is burned anyway.

## A.3 [VERIFY] -- the "~1.1% intermittent". REFUTED (mislabel); true intermittent share is 58%
Recomputed at the series grain (2025, 360 series; Syntetos-Boylan quadrants, shares among the 219
non-all-zero series):

| all-zero | smooth | erratic | intermittent | lumpy |
|---:|---:|---:|---:|---:|
| 39.2% | 39.3% | 0.9% | **58.0%** | 1.8% |

The old figure flagged `ADI>1.32 & CV^2>0.49`, which is the **lumpy** quadrant (1.8%), and called it
intermittent. The true intermittent share is **58%**, so excluding Croston/TSB (justified as
"intermittency ~1%") was based on a mislabel. `diagnostics.py` now reports the four quadrants and
`assets/temporal/temporal_e0_diagnostics_2025.md` was regenerated. **Croston/TSB is reopened** for the
addendum.

## A.4 [VERIFY] -- seasonal_factor loses -53.5% on November. FINDING: estimator flaw (not a code bug)
For target 202411 the global `seasonal_factor` applies the pooled calendar index
`rate(service, "11") / service mean` from the training window (2023-01..2024-10). The index for
November is **0.359 for hormonal_targeted_therapy** (breast 0.893, others 0.90-1.17); median of the
applied factors is 0.898, min 0.359, max 1.175, no NaNs and no zeros.
- **Not a code bug:** no NaN/zero/misalignment/offset problem (the earlier suspicion is refuted).
- **Estimator flaw:** the index pools years with different levels (breast pooled rate 8.41 in 2023 vs
  10.04 in 2024), so an earlier-year month is compared to a two-year mean and is biased low; low-count
  services (hormonal) are volatile and produce extreme indices. Applying that factor multiplicatively
  to the benchmark produces large errors. December (-1.38%) is near zero, and November is where it
  explodes.
Regression test added: `tests/test_temporal.py::SeasonalIndexTests` builds two years with a level
shift and no within-year seasonality and asserts the November index is biased far from 1.0.

## A.5 -- inference hygiene. FINDING: applied
- The global validation reports now carry a **per-window** table and the earlier robustness reports
  already show per-window, unweighted per-series mean, gain concentration and a cluster bootstrap.
- With **2-3 windows**, the series-only bootstrap **understates** uncertainty (common time shocks are
  not resampled). This is stated in the reports.
- The frozen v3 adoption threshold `X = 0.0` is **weak** (it accepts a CI lower bound of 0). Recorded
  here as a limitation; the frozen file `config/temporal_protocol_v3.json` is **not** changed. The
  addendum proposes `X >= 1%`.

## A.6 [VERIFY] -- the "17.85 observed-to-noise SD ratio". DEFINED, and contaminated
Reproducible in `src/final_model/seasonality.py`: for a service it is
`observed_sd_per_1000 / noise_expected_sd_per_1000` over the twelve 2025 months, where
`noise_expected_sd` is the SD the Poisson/exposure noise alone would produce. For breast_imaging 2025
it is 17.851 (12 months). Because it uses all twelve months, **it includes 202512 and is
contaminated** for the December question; the temporal docs should not lean on it. The future-value
formula is fully defined in that module; the addendum recomputes any seasonal statistic from
2023-2024 only.

## Part C -- exploratory development diagnostic (post-hoc; cannot support adoption)
Development windows only (2023-2024 panel, 21 windows), `assets/temporal/temporal_exploratory_dev.md`,
`pixi run temporal-exploratory`. Purpose: test whether level-estimation variance explains the earlier
loss (H1's rationale).

| model | mean rel. improvement (development) |
|---|---:|
| benchmark | 0.00% |
| trailing mean k=3 / k=6 / k=12 | +15.7% / +15.0% / +6.0% |
| level-only ETS alpha=0.05 / 0.1 / 0.2 / 0.3 / 0.5 / 0.7 / 0.9 | -25.0% / -9.4% / +7.2% / +14.1% / **+14.9%** / +8.4% / -0.3% |

Reading: a **bounded, moderate level estimator** (alpha ~0.3-0.5, or a 3-month trailing mean) beats
the benchmark on development by ~15%, while extreme alphas lose (0.05: -25%). This is consistent with
the variance hypothesis (default AutoETS searched a large space with AICc and overfit). It is
**exploratory and development-only**: it chooses nothing for adoption, and the previous development
edge reversed on validation, so the gate and a clean final still decide. It motivates H1 and V2 in
`temporal_addendum_01.md`.
