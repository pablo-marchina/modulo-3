# Refresh-Month Policy (Artifact 8, #209)

> Purpose: single source of truth for what `pixi run refresh-month` may and may not change, and for when a new operational version is built. It complements the frozen pre-registration (`assets/final_model/preregistration_art8.md`), which it does not edit or redefine. The version-in-use details live in the committed operational table and decision record, never restated here.

---

## 1. Scope

`pixi run refresh-month --month YYYYMM` (`scripts/refresh_month.py`) refreshes one 2025 month end to end: download, completeness-report upsert, month gate, V2 build with the frozen July recipe, content gate, operational scoring, export, and manifest merge. It refits nothing. Retraining or retuning is out of scope for this pipeline (issue #209).

| Field | Value | Where |
|---|---|---|
| Task | `refresh-month` | `pixi.toml` |
| Script | `scripts/refresh_month.py` | repository |
| Months accepted | the twelve 2025 months | `build_monthly_panel_2025.MONTHS` |

---

## 2. A refresh never creates a version

A refresh scores a month with the version already pinned in the committed operational table. It never fits, retunes, or writes a table or a decision record.

| Question | Answer | Source |
|---|---|---|
| Does a refresh fit anything? | No. It calls `final_decision.load_operational_table`, never `final_decision.fit_operational` | `scripts/refresh_month.py` |
| Which version does it score with? | The one pinned in the committed table (`model_version` currently `"2025"`) | `assets/final_model/operational_rate_table_2025.json` |
| Which origin does the scoring use? | `OPERATIONAL`, for the in-memory scoring and contract checks; the export does not carry it | `final_decision.OPERATIONAL_ORIGIN` |
| What does it write? | The git-ignored month export and the committed non-row-level panel manifest entry | `scripts/refresh_month.py` |

`load_operational_table` rebuilds the `scoring.RateTable` the file describes and raises if the file is not the operational table `final_decision` wrote, so a refresh cannot silently score against a different artifact.

**Upload rule.** The origin of a refreshed month is chosen by the uploader, not by the export: the export is the V2 shape plus `reference_month` and carries no origin column, so the origin is a `POST /datasets` parameter (`scripts/refresh_month.py`, `upload_origin_notice`). A refresh of a month inside the frozen test window (`config.TEST_MONTHS`, `202508` to `202512`, including the DoD month `202512`) must be uploaded with `prediction_origin="OPERATIONAL"`. Otherwise the dashboard tags it `OUT_OF_TIME`: `dashboard/backend/app/ingest.py` defaults a test-window month to `OUT_OF_TIME` (`default_prediction_origin`). `scripts/refresh_month.py` prints this requirement for a test-window month.

---

## 3. A new version is a deliberate, recorded step

A new operational version is produced only by re-running the operational build task after a recorded decision. It is never a side effect of a refresh.

| Step | Detail | Source |
|---|---|---|
| Task | `pixi run build-final-decision` (`python src/final_model/final_decision.py`) | `pixi.toml` |
| What it does | Refits the selected estimator on every row of the fit window through `scoring.fit_rate_table(..., operational=True)` and writes a new operational table plus the decision record | `final_decision.fit_operational`, `final_decision.operational_table_payload` |
| Version name | The fit window it was fit on; currently the calendar year 2025 (`OPERATIONAL_VERSION = "2025"`) | `final_decision.py` |
| Outputs | `assets/final_model/operational_rate_table_2025.json`, `assets/final_model/final_model_decision_art8.json` and `.md` | `final_decision.py` |
| Gating decision | A recorded decision; the build reads the frozen inputs and decides nothing itself | `final_decision.py` module docstring |

---

## 4. Trigger conditions

A new version is required when any one of the following holds.

1. **A month falls outside the current fit window.** The table is fit on exactly `config.SEASONALITY_MONTHS`, the twelve 2025 months; the build checks that the panel holds exactly those months (`final_decision.load_panel`) and records `fit.months` as that tuple. A new season or year needs a new version.
2. **A change to the pre-registered schema.** The features (`config.FEATURE_COLS`: `SG_UF_BENEFICIARIO`, `category`, `age_bucket`, `SEXO`), the target (`config.TARGET_COLUMN`: `rate_per_1000`), or the exposure (`config.EXPOSURE_COLUMN`: `QT_BENEFICIARIO_ATIVO`) changes.
3. **An explicit decision to widen the fit window.** Extending coverage beyond the registered twelve months is a recorded choice, not an automatic follow-on of a refresh.

---

## 5. In-window refresh is idempotent

For a month already inside the fit window (a 2025 month), a refresh rebuilds that month's V2 table and its month prediction base, then merges only that month into the committed panel manifest. The operational version and the operational table are left unchanged. Re-running the same month reproduces the same month outputs and never rewrites the operational table.

---

## 6. Provenance and non-evidence

- **Previous versions are kept.** A version build writes a new operational table and decision record; the earlier version's committed table and decision record are retained, not edited in place.
- **Operational metrics are never independent evidence.** The operational table is in-sample by construction: it was fit on every row it scores. No operational performance metric is computed or reported (`final_decision.py`), and the status field says so in the committed table.
- **Provenance, not vanity metrics.** The operational (re)build records each month's panel hash in the committed table (`panel.months[...].sha256_lf`, with the stacked panel as `panel.stacked.sha256_lf`) and the build time, together with the produced base's sha256 and row count, in the git-ignored build log `outputs/prediction_base_operational_2025_build.csv` (`final_decision.OPERATIONAL_BUILD_LOG`). No time-dependent field enters a committed record; a refresh's month content stays in the git-ignored `outputs/refresh_month_<month>.csv`, and the committed manifest keeps only non-row-level counts (rows, municipalities, exposure, events).

---

## 7. Partial-reporting caveat

November and December 2025 look partly incomplete by observed claim volume. This is reported, never a block reason. The month gate blocks only on a missing or invalid required file, and the content gate blocks only on a structurally incomplete table (missing service or stratum, or a shifting exposure); the volume diagnostic is explicitly "reported, never blocking" (`out_of_time.volume_diagnostics`). A low-volume month is scored and exported with the same version as any other in-window month.

---

## References

- Frozen pre-registration: `assets/final_model/preregistration_art8.md` (read-only).
- Operational table: `assets/final_model/operational_rate_table_2025.json`.
- Decision record: `assets/final_model/final_model_decision_art8.md`.
- Pipeline: `scripts/refresh_month.py`; build: `src/final_model/final_decision.py`; configuration: `src/final_model/config.py`.
