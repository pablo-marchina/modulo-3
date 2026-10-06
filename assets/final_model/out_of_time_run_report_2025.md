# Out-of-time test: run report (Artifact 8)

This note reports a repeat execution of the pre-registered one-shot out-of-time test, as `preregistration_art8.json` requires for anything that departs from "scored once". It changes no number and no decision.

## What happened

- The one-shot script `scripts/evaluate_out_of_time_once.py` was executed twice on the same code commit (`4e73a0d`) with the same registered files and the same July fit source (`fit.source_sha256_lf` identical in both locks).
- **First execution, 22:31 UTC on 2026-10-05, on the author's machine.** Its lock is the official record and is the one committed in this change (`assets/final_model/out_of_time_lock_2025.json`, sha256 of the file with LF line endings `4b8ab0f6d0c3e607761976cb46e9436f65f9b8e6340a3c7689122704fa6e5a6c`).
- **Second execution, 22:34 UTC on 2026-10-05, at a reviewer's request on his machine,** to obtain a local lock for the explainability report. His clone did not yet contain the first lock, and the write-once guard only looks at the local working tree, so it did not stop the run. That lock was committed on the explainability branch for a few minutes, removed again (`88627a6`) and never reached `develop`. The explainability report was regenerated from the official lock.

## How the two runs differ

- Same decision: `stratified_rate_benchmark` is selected, and no challenger qualifies in either run (`n_months = 5`, `required_wins = 4`).
- The five rate-table, AutoML, decision-tree, HGB-Poisson and gradient-boosting results are identical to the last digit. Only `poisson_regression, random_forest` differ: 348 of 2268 metric entries, by at most 0.0255 (a single sealed-subset cell), and by 0.0004 on the pooled Poisson Regression value.
- The Artifact 7 reproduction check differs for Poisson Regression only (1.1384889 in the first run, 1.1388029 in the second, against 1.1388029 recorded). Notebook 7 already records that this solver gives 1.1368, 1.1385, 1.1388 or 1.1408 on the same hash-identical data on different machines, so the spread is a property of the solver across environments and not of the data or the code. Both values are inside the registered tolerance.
- The five Aug-Dec month hashes differ because each machine hashes its own git-ignored local build of `data/interim/panel_2025/`. The row counts and the completeness gate are identical.

Pooled exposure-weighted MAE, Aug-Dec 2025, all municipalities:

| Candidate | First run (official) | Second run | Difference |
|---|---:|---:|---:|
| stratified_rate_benchmark | 0.6652 | 0.6652 | +0.0000 |
| automl_champion | 0.6688 | 0.6688 | +0.0000 |
| hgb_poisson | 0.6712 | 0.6712 | +0.0000 |
| decision_tree | 0.7023 | 0.7023 | +0.0000 |
| poisson_regression | 0.7576 | 0.7580 | -0.0004 |
| random_forest | 0.8556 | 0.8556 | +0.0000 |
| gradient_boosting | 1.0764 | 1.0764 | +0.0000 |

## What is and is not claimed

- The official lock is the first run. The second run produced no choice and no tuning, and nothing was decided from it.
- The "scored once" contract was broken in letter by a repeat execution; this report is the disclosure. The repeat could not have changed the outcome, since the registered rule gives the same decision on both locks.
- The guard that refuses a second run checks only the working tree it runs in. A shared record of the lock (the committed file) is what makes the run one-shot across clones, which is why only the committed lock counts.
