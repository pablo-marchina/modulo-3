# Artifact 8 final merge readiness

Branch: `feat(#252)/art8-final-model-publication`
Base: `origin/develop`
Compatibility target checked: `origin/comparison-autoetl-arima`

## Single delivery decision

The production-facing Artifact 8 delivery remains centered on one operational model:
`stratified_rate_benchmark`.

The 18,005-series classical benchmark was incorporated as model-discovery evidence,
not as a second production path. Its best course-level TAPI-compliant candidate was
`AGTabularWeighted::temporal_full::LightGBM_r42` with WMAE `0.410529`, but it is not
promoted in this branch because the current committed Artifact 8 production path has
the stronger documented decision record, scoring contract, dashboard integration, and
out-of-time acceptance evidence.

## Traceability matrix

| Date | Card | Commit | Main files | Rubric criterion | Validation |
| --- | --- | --- | --- | --- | --- |
| 2026-09-29 | #248 | `bae4924` | `documents/extras/art8_final_delivery_traceability.md` | Final scope, publication blockers, and single-model boundary | Delivery criteria documented before model/document edits |
| 2026-09-30 | #249 | `b1adc2a` | `assets/final_model/classical_benchmark_18005.*` | Benchmark evidence and model justification | Evidence kept as lightweight Markdown/JSON; heavy artifacts excluded |
| 2026-10-01 | #250 | `b22b1a1` | `assets/final_model/final_model_decision_art8.*` | Final chosen model and explainability narrative | Decision file keeps one production model and records why classical benchmark is not promoted |
| 2026-10-05 | #251 | `7b35542` | `README.md`, `documents/documentation.md`, `notebooks/8_final_model.ipynb` | Colab organization; Sections 2, 4.5, and 5; hypothesis verdicts | Documentation and notebook point to the same final model |
| 2026-10-06 | #252 | this commit | `documents/extras/art8_final_merge_readiness.md` | Publication readiness, QA, and MR compatibility | Pytest passed; Matheus branch test merge passed; notebook execution blocked locally by Jupyter permission |

## Validation log

### Passed

- JSON validation passed for:
  - `assets/final_model/final_model_decision_art8.json`
  - `assets/final_model/classical_benchmark_18005.json`
  - `notebooks/8_final_model.ipynb`
- Critical tests passed:
  - Command: `pytest -q tests/test_scoring_contract.py tests/test_final_decision.py tests/test_out_of_time.py`
  - Result: `59 passed, 6 subtests passed in 95.50s`
- Local compatibility test with Matheus' branch passed:
  - Command: `git merge --no-commit --no-ff origin/comparison-autoetl-arima`
  - Result: automatic merge completed without conflicts.
  - Auto-merged files during the test: `.gitlab-ci.yml`, `pixi.toml`.
  - The test merge was aborted afterward so this branch remains independent.
- Scope check:
  - No model dumps, `.pkl` files, ZIPs, backup folders, or benchmark bulk outputs were included.
  - The diff remains limited to final model evidence, notebook/documentation alignment, and readiness records.

### Limitation

- Artifact 8 notebook QA was attempted with:
  - Command: `python -m src.qa.artifact8_qa --execute --notebook-only`
  - Result: failed because Jupyter could not start in this Windows host with `[WinError 5] Acesso negado`.
  - Interpretation: this blocks local execution verification in this environment, but the notebook JSON itself remains valid and the production model tests passed.

## Merge positioning

This branch intentionally does not duplicate Matheus' temporal implementation files.
The compatibility test shows that both branches can be merged into `develop` without
file conflicts, while this branch provides the final Artifact 8 publication package,
decision record, and single-model narrative needed for the unified delivery.
