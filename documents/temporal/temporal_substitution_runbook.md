# Temporal extension -- substitution runbook (mode B: new model)

How to replace the official stratified-rate benchmark with the best documented temporal candidate
(V8 leading) **once the clean 2026 final passes the pre-registered adoption rule**. Mode B: the
winner becomes a **new model version**, the stratified benchmark stays in the code as the permanent
fallback. Nothing here has run yet.

## 0. Preconditions (do not start otherwise)
- The **2026 TISS** archives are published and the **2026 census** exists (census 01-03 already do).
- Protocol v3 and Addenda 01-05 are frozen (tags `protocol-v3-frozen`, `addendum-01..05-frozen`).
- The 2026 final is **reserved**: build it into a separate path, hash it, and do not score it before
  the single evaluation run.

## 1. Build and lock the clean final
```bash
# from the repository root
pixi run panel-multi --years 2026                 # fetch 2026 raw
pixi run panel-multi-v2 --years 2026              # build 2026 V2 tables (no shim needed; 2023+ schema)
```
Then lock it (one-time, appends an access log; produces `assets/temporal/temporal_final_lock.json`
with the sha256 and the months):
```bash
pixi run temporal-final-lock --years 2026
```
The December factor for 2026 uses prior years **2023 and 2024 only** (December 2025 is BURNED).

## 2. Score the pre-registered finalists once
The final evaluation reuses the honest-test harness (expanding-origin, no tuning) on the locked
final, one run per candidate:
```bash
PANEL=data/interim/panel_2026_2026/modeling_panel_v2_2026_2026.csv   # path depends on the build
pixi run temporal-honest --panel $PANEL --eval-years 2026 --lam 1.0 --tag final-2026-v6
pixi run temporal-honest --panel $PANEL --eval-years 2026 --lam 0.5 --tag final-2026-v7
pixi run temporal-honest --panel $PANEL --eval-years 2026 --lam-rule --tag final-2026-v8
```
Each writes pooled/unweighted WMAE, Poisson deviance, per-window, per-service and the bootstrap CI.
Assemble the observed windows and the single final result into one JSON (schema in `adopt.py`), e.g.
`assets/temporal/temporal_final_eval.json`. This runs **once**.

## 3. Apply the gate and the adoption rule
```bash
pixi run temporal-adopt --eval assets/temporal/temporal_final_eval.json
```
`src/temporal/adopt.py`:
1. **Gate** (before the final, on the observed windows): a candidate must improve aggregate WMAE by
   `> 2%` in `>= 2/3` of the observed windows. No candidate passes -> stop (outcome B stands).
2. **Adoption** (on the clean final): CI lower bound `>= 1%`, win rate `>= 0.50` weighted **and**
   unweighted, gain concentration `<= 0.73`, improvement in `>= 2 of 3` windows, and the **same sign**
   on the final.
It emits a **decision record** (fill `temporal_decision_record_template.md`) and sets `adopted` in
`config/temporal_adoption.json`.

## 4. Substitute (only if adopted)
1. Set `config/temporal_adoption.json`: `adopted = "<V8|V6|V7>"`, `mode = "replacement"`.
2. Regenerate the prediction base with the new model version:
   ```bash
   pixi run build-prediction-base        # reads the adopted model version from the config
   ```
   The new rows carry `model_version = "<id>_2026"` and `prediction_origin = "OPERATIONAL"`; the
   stratified benchmark remains computed and recorded as the fallback.
3. Deploy the backend (dashboard reads the new base from Neon): `pixi run -e dashboard-load
   dashboard-load-neon`, then the dashboard serves the new version.
4. **Shadow mode first**: keep serving the benchmark for `shadow_cycles` (default 3) while logging
   the candidate's rolling WMAE; then flip the served version if it holds.

## 5. Rollback
Revert `config/temporal_adoption.json` to `adopted = null` (or `mode = "benchmark"`); the
stratified benchmark is always computed, so rollback is a config change and a reload.

## 6. Version and announce
```bash
git tag model-adopted-<id>-2026
```
Update `README.md` and the dashboard with the adopted version and its metrics; keep the original
`README` sentence about the stratified benchmark as the fallback.

## Status
Final: **PENDING** (2026 not published). No candidate is adopted; the runbook is ready.
