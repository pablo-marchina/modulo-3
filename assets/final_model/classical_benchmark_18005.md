# Classical benchmark evidence on 18,005 series

This artifact records useful local benchmark evidence for the final Artifact 8 delivery. It is intentionally lightweight: it keeps the reviewer-facing summary and excludes model binaries, zipped benchmark folders and generated dumps.

The underlying run manifest and screening analysis were produced offline under `assets/automl_benchmark_v3/promoted_full_18005/` and are not committed in this branch. Treat the figures below as model-discovery context, not as a frozen Artifact 8 decision record. The frozen production evidence remains `assets/final_model/final_model_decision_art8.{json,md}` and the Artifact 8 release manifest.

## Scope

- Experiment: `V3_PROMOTED_FULL_BENCHMARK`.
- Input universe: 18,005 series.
- Evaluation months: January to December 2025.
- Predictions expected per model: 216,060.
- Prediction rows loaded in the analysis: 1,944,540.
- Recorded failures: 0.

The benchmark is model-discovery evidence. It is not a replacement for the pre-registered Artifact 8 production decision unless a candidate also has a complete operational scoring path, a final decision record and a dashboard-ready prediction base.

## Course-official boundary

The course estimator is restricted to the TAPI classical-ML boundary. Under that boundary, the relevant candidates from the local benchmark are:

| Rank | Candidate | Family | WMAE | Delta vs full-screening reference | Probability better than reference |
|---:|---|---|---:|---:|---:|
| 1 | `AGTabularWeighted::temporal_full::LightGBM_r42` | LightGBM | 0.410529 | +0.029664 | 0.0000 |
| 2 | `AGTabular::temporal_full::CatBoost_r60` | CatBoost | 0.414037 | +0.032775 | 0.0046 |
| 3 | `AGClassicalTS::AutoETS` | ETS | 0.415447 | +0.034634 | 0.0000 |
| 4 | `Baseline::moving_average_3` | Baseline | 0.423770 | +0.042746 | 0.0000 |
| 5 | `Baseline::last_value` | Baseline | 0.464157 | +0.083133 | 0.0000 |
| 6 | `AGTabularWeighted::temporal_full::RandomForest_r127` | Random Forest | 0.504503 | +0.123479 | 0.0000 |
| 7 | `Baseline::seasonal_naive` | Baseline | 0.543854 | +0.162830 | 0.0000 |

Every classical candidate is worse than the full-screening reference on this offline benchmark (`delta_vs_full_screening_reference` is positive), so the benchmark does not show a classical model beating that reference. It only ranks the classical candidates within the course boundary.

Chronos and TimesFM are useful experimental context for model discovery, but they are not promoted as the course-official estimator because the final delivery is restricted to classical ML.

## Final-delivery interpretation

The best classical candidate within this local benchmark is `AGTabularWeighted::temporal_full::LightGBM_r42`. It improves the model-discovery narrative, but it does not replace the production Artifact 8 model in this branch.

The final production model remains `stratified_rate_benchmark` because it is the only candidate that currently has all of the following committed together:

- a pre-registered one-shot out-of-time decision record;
- an operational scoring path in `src/final_model/scoring.py`;
- an operational rate table and prediction-base contract for the dashboard;
- a notebook and documentation path that can be executed and reviewed without model binaries.

This preserves a single production model while still using the 18,005-series benchmark to strengthen the final discussion and identify the next classical challenger to operationalize.
