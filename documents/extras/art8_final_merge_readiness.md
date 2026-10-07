# Artifact 8 final merge readiness

Branch: `feat(#252)/art8-final-model-publication`
Base: `origin/develop`
Compatibility target checked: `origin/develop` after the Artifact 8 release freeze

## Single delivery decision

The production-facing Artifact 8 delivery remains centered on one operational model:
`stratified_rate_benchmark`.

The 18,005-series classical benchmark was incorporated as model-discovery evidence,
not as a second production path. Its best classical candidate within the offline
benchmark was `AGTabularWeighted::temporal_full::LightGBM_r42` with WMAE `0.410529`.
It is not promoted in this branch because every classical candidate is worse than the
full-screening reference in that benchmark, and because the current committed Artifact
8 production path has the frozen decision record, scoring contract, dashboard
integration, and out-of-time acceptance evidence.

## Traceability matrix

| Date | Card | Commit | Main files | Rubric criterion | Validation |
| --- | --- | --- | --- | --- | --- |
| 2026-09-29 | #248 | `bae4924` | `documents/extras/art8_final_delivery_traceability.md` | Final scope, publication blockers, and single-model boundary | Delivery criteria documented before model/document edits |
| 2026-09-30 | #249 | `b1adc2a` | `assets/final_model/classical_benchmark_18005.*` | Benchmark evidence and model justification | Evidence kept as lightweight Markdown/JSON; heavy artifacts excluded |
| 2026-10-01 | #250 | `b22b1a1` | superseded by `origin/develop` freeze | Final chosen model and explainability narrative | Frozen decision files from #239 are preserved unchanged |
| 2026-10-05 | #251 | `7b35542` | superseded by `origin/develop` freeze | Colab organization; Sections 2, 4.5, and 5; hypothesis verdicts | Executed notebook and documentation from the freeze are preserved unchanged |
| 2026-10-06 | #252 | this commit | `documents/extras/art8_final_merge_readiness.md` | Publication readiness, QA, and MR compatibility | Branch merged with current `develop`; frozen artifacts remain aligned with the release manifest |

## Validation log

### Passed

- Merge with current `origin/develop` completed in this branch after resolving the three expected
  conflicts (`README.md`, `documents/documentation.md`, `notebooks/8_final_model.ipynb`) in favor of
  the frozen `develop` content.
- Frozen Artifact 8 files are intentionally left as they are on `develop`:
  - `assets/final_model/final_model_decision_art8.{json,md}`
  - `notebooks/8_final_model.ipynb`
  - `assets/final_model/art8_release_manifest_2025.{json,md}`
- JSON validation passed for:
  - `assets/final_model/classical_benchmark_18005.json`
- Critical tests passed:
  - Command: `pytest -q tests/test_scoring_contract.py tests/test_final_decision.py tests/test_out_of_time.py`
  - Result: `59 passed, 6 subtests passed in 95.50s`
- Scope check:
  - No model dumps, `.pkl` files, ZIPs, backup folders, or benchmark bulk outputs were included.
  - The MR-specific diff is limited to the lightweight classical benchmark summary and readiness records.

### Limitation

- The previous local notebook execution attempt on this branch is no longer used as evidence. The
  executed notebook from the Artifact 8 release freeze is preserved from `develop`, and the release
  manifest remains the authority for its hash.
- The 18,005-series benchmark summary points to offline source paths under
  `assets/automl_benchmark_v3/promoted_full_18005/`; those source files are not committed here.

## Merge positioning

This branch is now based on current `develop`, including the #239 Artifact 8 release freeze.
Merge this branch before !210 if the team wants the Artifact 8 publication notes in first; if !210
lands first, rebase this branch again and keep the frozen Artifact 8 files from `develop`.
The two branches both touch high-level documentation, so the intended rule is: temporal-extension
content belongs to !210, while this branch only carries Artifact 8 publication notes and the
lightweight classical-benchmark summary.
