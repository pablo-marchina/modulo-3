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
2. **The locked final (202512) was never read or scored.** The gate failed at validation, so the plan
   ends the study at outcome B; no final-partition access, no lock file and no access log were
   needed. The final slice remains untouched and reserved.
3. The benchmark was implemented as the **exposure-weighted pooled rate of the training window**
   (refit per origin), not the official July-only fit (plan §17.1). This is the honest temporal
   baseline for a rolling-origin study.

## Scope of the conclusion
Per plan §16, this speaks only to **classical local models and hybrids with the benchmark** at this
grain and horizon; it must not be read as "temporal models do not help" in general. Seasonal models
were ineligible (12 months < 2 cycles) and Croston/TSB were excluded (intermittency ~1%).

## Not pursued (exploratory, plan §5.3/§10)
V-H1/V-H2 hierarchical variants, the ensemble (E4) and the group selector (E5) were not run: the
plan ends the study at outcome B. Continuing would require a **new pre-registration**, because the
validation partition has already been consumed by the gate.
