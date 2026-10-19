# Temporal forecasting extension -- report index (2025)

Single index for the `comparison-autoetl-arima` study (plan v3). Protocol: `config/temporal_protocol_v3.json` (frozen).

## Outcome

**B** -- the stratified-rate benchmark stands; Pablo's exploratory AutoETS signal is not replicated (gate FAIL).

## Tables

- E0 diagnostics: `../../../assets/temporal/temporal_e0_diagnostics_2025.md`
- E1 development: `../../../assets/temporal/temporal_e1_development_2025.md`
- E2 validation: `../../../assets/temporal/temporal_e2_validation_2025.md`
- Global count models (2025): `../../../assets/temporal/temporal_global_validation_2025.md`
- Global count models (multi-year): `../../../assets/temporal/temporal_global_validation_multiyear.md`
- Robustness of the ensemble (2025): `../../../assets/temporal/temporal_robustness_2025.md`
- Robustness of the ensemble (multi-year): `../../../assets/temporal/temporal_robustness_multiyear.md`
- Metrics comparison (official vs all models): `../../../assets/temporal/temporal_metrics_comparison.md`
- Honest out-of-sample test (V6, 2022): `../../../assets/temporal/temporal_honest_test.md`
- Honest retro (V7 shrinkage, 2022): `../../../assets/temporal/temporal_honest_test_v7.md`
- Honest retro (V8 reliability rule, 2022): `../../../assets/temporal/temporal_honest_test_v8.md`

## Documents

- Study index: `documents/extras/temporal/README.md`
- `documents/extras/temporal/temporal_protocol_v3_freeze.md`
- `documents/extras/temporal/temporal_outcomes_deviations.md`
- `documents/extras/temporal/temporal_results_2025.md`
- `documents/extras/temporal/temporal_multiyear_plan.md`
- `documents/extras/temporal/temporal_multiyear_results.md`
- `documents/extras/temporal/temporal_ensemble_verdict.md`
- `documents/extras/temporal/temporal_audit_a1_a6.md`
- `documents/extras/temporal/temporal_audit_summary.md`
- `documents/extras/temporal/temporal_addendum_01.md`
- `documents/extras/temporal/temporal_addendum_02.md`
- `documents/extras/temporal/temporal_addendum_03.md`

## Per-partition data hashes (sha256)

Panel: `data/interim/panel_2025/modeling_panel_v2_2025.csv`. Development/validation/final slices are disjoint and sum to the reference months.

| partition | months | sha256 |
|---|---|---|
| development | 202501, 202502, 202503, 202504, 202505, 202506, 202507, 202508 | `eaa504778b5341bc094987c381d263b54cc5f3a72a32af5e1b92e2179a09d6c5` |
| validation | 202509, 202510, 202511 | `c11456d87a353674a026cde00677e1ee769378a02b540ccab16bc740dfa27a65` |
| final | 202512 | `aacff3dc227b54057094f5e3a6b51c2039034f91f733ea5d80ade45aeab7a4e2` |

> **Final slice note.** The final slice (202512) was never *scored* by the temporal models,
> but it *was read*: the 2025 seasonality scan (#179) used all twelve months, the E0
> diagnostics load the full 2025 panel, and this report hashes the slice. It is therefore
> **BURNED for any December hypothesis** (see `temporal_outcomes_deviations.md`, deviation 2).

## Reproduce

```bash
pixi run temporal-e0      # diagnostics
pixi run temporal-e1      # development main round
pixi run temporal-e2      # validation + gate E1->E2
pixi run temporal-report  # this index and the hashes
```
