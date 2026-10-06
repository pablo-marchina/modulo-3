# Temporal extension -- substitution runbook (mode B: new model)

How to replace the official stratified-rate benchmark with the best documented temporal candidate
(V8 leading) **once the clean 2026 final passes the pre-registered adoption rule**. Mode B: the
winner becomes a **new model version**, the stratified benchmark stays in the code as the permanent
fallback. Nothing here has run yet.

## 0. Preconditions (do not start otherwise)
- The **2026 TISS** archives are published and the **2026 census** exists (census 01-03 already do).
- Protocol v3 and Addenda 01-05 are frozen (tags `protocol-v3-frozen`, `addendum-01..05-frozen`).
- The 2026 final is **reserved**: lock its rows by hash and do not score it before the single
  evaluation run.

## 1. Build the history panel and lock the clean final
The December factor for a 2026 target needs 2023-2025 history, but December 2025 is BURNED, so the
panel must carry 2023-2025 **and** the reserved 2026 in one file (a 2026-only panel has no history,
and the old `temporal-honest` path would silently skip every target):
```bash
# from the repository root
pixi run panel-multi --years 2023,2024,2025,2026      # fetch raw
pixi run panel-multi-v2 --years 2023,2024,2025,2026   # build: data/interim/panel_2023_2026/
```
Lock the reserved 2026 months (one-time, appends an access log). The lock hashes only the 2026 rows,
so it is the same whether or not the earlier years sit beside them, and the final evaluation refuses
to run if those rows ever change:
```bash
pixi run temporal-final-lock --years 2026 --panel data/interim/panel_2023_2026/modeling_panel_v2_2023_2026.csv
```
The December factor for 2026 uses prior years **2023 and 2024 only** (December 2025 is BURNED).

## 2. Score the pre-registered finalists once
`temporal-final-eval` scores the locked final (expanding-origin, no tuning) with an **explicit
allowed-history window** and always removes the BURNED months (`BURNED_MONTHS = ("202512",)`), so the
2026 December factor can only see 2023-2024. It verifies the lock hash first and stops with a clear
message if no final window can be scored:
```bash
pixi run temporal-final-eval \
  --panel data/interim/panel_2023_2026/modeling_panel_v2_2023_2026.csv \
  --lock assets/temporal/temporal_final_lock.json \
  --history-start 202301 --history-end 202611 \
  --exclude-months 202512 \
  --candidates V6,V7,V8 --tag final-2026
```
It writes per-candidate pooled/unweighted WMAE, the bootstrap CI and the windows improved to
`assets/temporal/temporal_final_eval_final-2026.{json,md}`, in the `adopt.py` schema. Merge the
observed windows into that JSON (or pass `--observed <json>`), then apply the rule. This runs
**once**.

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
