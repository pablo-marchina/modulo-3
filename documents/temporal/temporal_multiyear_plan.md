# Temporal extension -- fork A: global count models + multi-year data

After outcome B (`temporal_outcomes_deviations.md`), the diagnosis was that the local per-series
AutoETS lost for two structural reasons, not for lack of merit:

1. **Wrong family.** The signal is sparse **counts** (96.2% of `claim_count=0`), not a continuous
   Gaussian rate.
2. **One year is not a season.** A future month of the same year never appears in its own training
   window, so **no** model (ETS, ARIMA, seasonal factor, GLM) can estimate the month effect from a
   single year. This is why the seasonal models fall back to the benchmark exactly on 2025
   (`assets/temporal/temporal_global_validation_2025.md` shows rel. improvement 0.00 for every model).

There **is** real temporal structure: the seasonality scan shows `breast_imaging` with an
observed-to-noise SD ratio of **17.85** (Nov index 0.836, Dec 0.689) --- and the study's final month
is exactly December. The official model ignores the month.

## What was built (this increment)
- `src/temporal/global_models.py`: **global** models that pool across series like the benchmark and
  learn the month effect from prior years --- `benchmark`, `seasonal_factor` (benchmark x a pooled
  per-service seasonal index), `poisson_glm` (Poisson on counts, log-exposure offset, service x month
  plus state/age/sex), and `seasonal_naive`. Evaluated with WMAE and **Poisson deviance**.
- `scripts/build_multi_year_panel.py`: multi-year ANS download that reuses the 2025 builder's
  validation machinery for any year range (TISS and ICB census are served back to 2015; 2024 URLs
  return 200).
- Task `pixi run temporal-global`; tests cover the seasonal lift with a prior year, the one-year
  fallback and the URL construction.

## Next steps to actually run fork A
1. **Fetch the history**: `pixi run panel-multi --years 2023,2024` (GB-scale; the existing 2025 tree
   is `data/raw/ans/panel_2025/`).
2. **Generalize the V2 build** (`scripts/build_panel_v2_2025.py`) to the year range, so a stacked
   multi-year panel exists. This re-executes the modeling recipe per month; earlier years may need
   TUSS/age checks.
3. **New pre-registration**: extend the protocol months to the multi-year panel and define the
   locked final as a **clean month after 202512 (2026)**. December 2025 is **BURNED** (its slice was
   read by the seasonality scan #179 and the E0 diagnostics; see deviation 2 in
   `temporal_outcomes_deviations.md`) and cannot serve as the final.
4. Keep the benchmark as the level; the target is capturing the **real seasonal effect** the official
   model ignores, not "temporal models in general".
