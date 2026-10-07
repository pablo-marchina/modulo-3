# Temporal extension -- outcome and deviations (2025)

Closes the `comparison-autoetl-arima` study under plan v3. Machine-readable outcome:
`assets/temporal/temporal_outcome_2025.json`.

## Outcome -- B
The quantitative gate E1->E2 (aggregate relative WMAE improvement > 2% in at least 2/3 of the
validation windows) **failed**: no temporal candidate passed. The **stratified-rate benchmark
stands**, and Pablo's exploratory AutoETS signal is **not replicated** on the 2025 monthly panel at
the series grain (`state x service x age_bucket x sex`).

Development had hinted at a small AutoETS edge (+3.12%, 1/4 windows, 39.9% fallback), which reversed
on validation (-6.23%, 1/3 windows) --- the classic signature of a fragile, non-reproducible signal.

## Deviations (plan §13)
1. **E1 was run once before the freeze** with provisional `[FILL IN]` defaults (`min_observations=1`,
   `sanity_cap_k=None`). That is development data, which the plan permits before the freeze; the
   numbers were superseded by the E1 rerun under `config/temporal_protocol_v3.json`. Recorded here.
2. **The locked final (202512) was never *scored*, but it *was read* --- and is therefore BURNED for
   any December hypothesis.** The temporal models (E1/E2/global) never scored it: the gate failed at
   validation and the study ended at outcome B, so no final window was evaluated by `evaluate.py` /
   `global_models.py`, and no final lock or access log were needed for that. However, 202512 was read
   by other code paths:
   - the **2025 seasonality scan** (#179, `src/final_model/seasonality.py`), whose `SEASONALITY_MONTHS`
     is all twelve months of 2025, produced the December-2025 index (breast_imaging 0.689) and the
     "observed-to-noise SD ratio 17.85" over 12 months;
   - the **E0 diagnostics** (`src/temporal/diagnostics.py` / `panel.load_panel`) load the full 2025
     panel, including 202512;
   - the **report** (`src/temporal/report.py`) hashes the final slice (sha256 in
     `assets/temporal/temporal_partition_hashes_2025.json`).
   Consequence: any December-seasonality result quoted from 2025 is contaminated, and **December 2025
   cannot serve as a reserved final** for the December overlay. A clean final must be a month after
   202512 (2026). This deviation supersedes the earlier "never read or scored" wording.
3. The benchmark was implemented as the **exposure-weighted pooled rate of the training window**
   (refit per origin), not the official July-only fit (plan §17.1). This is the honest temporal
   baseline for a rolling-origin study.
4. **Target immaturity (IBNR).** The raw TISS carries no submission/processing date, so completeness
   per reference month cannot be measured. December is low in 2023 and 2024 (reproducible), but the
   2025 November/December values are lower than both years and were downloaded far more recently, so
   they are plausibly incomplete. The reusable December effect is 2023-2024 only.
5. **Intermittency was mislabelled.** The E0 "~1.1% intermittent" flagged the **lumpy** quadrant;
   the true intermittent share at the series grain is **58%** of the non-all-zero series. Croston/TSB
   were therefore excluded on a wrong basis and are reopened for the addendum.
6. **The `seasonal_factor` estimator is flawed.** Its month index pools years with different levels
   and low-count services, so it produced extreme November factors (hormonal 0.359) and a -53.5%
   November loss; it is not a code bug but a flawed estimator.
7. **Inference limitation.** The adoption threshold `X = 0.0` in the frozen v3 protocol is weak, and
   the series-only bootstrap understates uncertainty with 2-3 windows.

Full evidence in `temporal_audit_a1_a6.md`.

## Scope of the conclusion
Per plan §16, this speaks only to **classical local models and hybrids with the benchmark** at this
grain and horizon; it must not be read as "temporal models do not help" in general. Seasonal models
were ineligible (12 months < 2 cycles); the Croston/TSB exclusion was based on a mislabel (see
deviation 5) and is revisited in the addendum.

## Not pursued (exploratory, plan §5.3/§10)
V-H1/V-H2 hierarchical variants, the ensemble (E4) and the group selector (E5) were not run: the
plan ends the study at outcome B. Continuing would require a **new pre-registration**, because the
validation partition has already been consumed by the gate.
