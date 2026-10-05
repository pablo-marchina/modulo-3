# Dashboard API contract

This is the contract between the backend and the dashboard frontend.

Base URL is the deployment root. Endpoints are served without a prefix (`/meta`, `/potential`,
...). Interactive schema is available at `/docs` and `/openapi.json`.

## Data sources

The API is backed by Postgres (Neon). Table `model_card` is seeded from the frozen Artifact 7
evidence (`assets/model_comparison/results/unified_development_model_comparison_202507.json`
and `sealed_holdout_lock_202507.json`). Tables `potential`, `segments` and `plan_city` are
seeded from synthetic data (`dashboard/backend/app/fixtures/synthetic_202507.json`), clearly
labelled `"synthetic": true`. That synthetic data will be replaced by the real model outputs.

In production, `potential` is loaded from the canonical V2 table
(`data/interim/modeling_dataset_v2_202507.csv`) by `dashboard/backend/load_neon.py`
(`pixi run -e dashboard-load dashboard-load-neon`), one row per
(municipality x service category x age bucket x sex). The loader scores every row with the
operational benchmark and marks sealed-holdout rows with `prediction_origin`. A later month is
added through `POST /datasets` (see below), which validates, scores and writes it as a new period.

The Artifact 7 inputs are read live from `ART7_RESULTS_DIR` when that directory contains the
frozen comparison and holdout lock (default: the repository's `assets/model_comparison/results/`).
When it does not, for example in a deployment that ships only `dashboard/`, the backend falls
back to the committed snapshot under `dashboard/backend/app/data/`, generated with
`pixi run -e dashboard dashboard-bundle-art7`. The gate and the model cards come from the same
source, so the two never disagree.

## Evidence types

Every row carries two values, an observed rate and a predicted rate, and each value has its own
evidence type. A zero claim count is an observation, not a proxy.

| Value | Meaning |
|---|---|
| `OBSERVED` | a directly observed value, including observed zeros |
| `OBSERVED_DERIVED` | a value derived from observed data |
| `MODEL_PREDICTED` | a model estimate |
| `POST_STRATIFIED` | a value adjusted after stratification |
| `SCENARIO_ALLOCATED` | a value allocated from a scenario |

The fields are `observed_evidence_type` and `predicted_evidence_type`.

## Measures and terminology

The target is an observed claims-based utilization rate, never a literal patient count.
Endpoints never sum services into a total called patients. A figure that spans services is
reported under `measure = "service_event_equivalents"`; a single-service figure uses
`measure = "service_expected_events"`.

## Sealed holdout

Rows from the sealed municipality holdout are part of the display. The holdout rule protects
model evaluation, not presentation. These rows carry
`prediction_origin = "SEALED_HOLDOUT"` so they stay identifiable; the operational model is
refit on every municipality. `prediction_origin` is `OOF_DEVELOPMENT`, `SEALED_HOLDOUT`, `OUT_OF_TIME` or
`OPERATIONAL`.

## Confidentiality: nothing `PARTNER_CONFIDENTIAL` reaches Neon

The partner's market-share export (Daiichi Sankyo) is confidential and must never be loaded
into Neon, in whole or in part. Enforced in `app/confidentiality.py`:

- Refused columns: `MARKET_SHARE_PCT`, `MARKET_SHARE_PCT_INT`, `CD_CNES`,
  `NM_ESTABELECIMENTO_SAUDE`.
- Refused source paths: anything under `data/raw/partner/`, `data/interim/market_share_*` or
  `data/interim/market_structure_*`.
- `POST /datasets` with `source = "partner"` is rejected.

Only ANS-derived aggregates and model outputs at the municipality/service/age/sex grain are
served. No operator identifier is exposed by any endpoint.

## The release/holdout gate (provisional)

`GET /plans` is provisional. The sprint plan reshapes `plan_city` as potential by operator and
plan, gated by `PASS`, `WARN` and `BLOCK`, so this endpoint and its gate will change.

Today the gate opens when both hold:

1. `assets/model_comparison/results/art7_release_manifest_202507.json` exists, and
2. `assets/model_comparison/results/sealed_holdout_lock_202507.json` has
   `holdout_decision.status == "final"`.

When the gate is closed, `GET /plans` returns **409** with:

```json
{
  "detail": "plans are gated",
  "gate": { "open": false, "reason": "art7 release manifest is missing", "provisional": true }
}
```

The current gate status is always available from `GET /meta` -> `gate`.

## Authentication

- On Vercel the `GET` endpoints are public.
- `POST /datasets` requires the header `X-API-Key: <DASHBOARD_API_KEY>`. A missing or wrong key
  returns **401**; if the server has no key configured it returns **503**.

---

## Endpoints

### `GET /health`

Liveness and database readiness probe. Returns `degraded` (still HTTP 200) when the database is
unreachable.

```json
{ "status": "ok", "environment": "local" }
```

### `GET /meta`

Everything the frontend needs to build its filters. Age buckets and states come back in
canonical order, not alphabetical.

```json
{
  "periods": [
    { "period_code": "202507", "label": "July 2025 (synthetic)",
      "reference_month": "2025-07-01", "source": "synthetic", "is_current": true }
  ],
  "services": ["biopsy_diagnostic", "breast_imaging", "hormonal_targeted_therapy",
               "other_procedural", "radiotherapy"],
  "ufs": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
  "age_buckets": ["<40", "40-49", "50-59", "60-69", "70+", "Unknown"],
  "sexes": ["Feminino", "Masculino"],
  "evidence_types": ["OBSERVED", "OBSERVED_DERIVED", "MODEL_PREDICTED", "POST_STRATIFIED",
                     "SCENARIO_ALLOCATED"],
  "prediction_origins": ["OOF_DEVELOPMENT", "SEALED_HOLDOUT", "OUT_OF_TIME", "OPERATIONAL"],
  "models": ["decision_tree", "gradient_boosting", "hgb_poisson", "poisson_regression",
             "random_forest", "stratified_rate_benchmark"],
  "gate": { "open": true, "reason": "release manifest present and sealed holdout decision is final",
            "provisional": true }
}
```

### `GET /potential`

Filtered rows at the (municipality x service x age bucket x sex) grain, ordered by
`cd_municipio`, `category`, `age_bucket`, `sexo` so pagination is deterministic.

| Query param | Type | Description |
|---|---|---|
| `period` | string | `period_code`, e.g. `202507` |
| `uf` | string | two-letter state code |
| `municipality` | string | `cd_municipio` |
| `service` | string | `category` |
| `age` | string | `age_bucket` |
| `sex` | string | `sexo` |
| `observed_evidence_type` | string | one of the evidence types |
| `predicted_evidence_type` | string | one of the evidence types |
| `limit` | int | default 25000, max 100000 |

The response always carries an `X-Total-Count` header with the number of matching rows before
`limit` is applied, so the caller can detect truncation.

```json
[
  {
    "period_code": "202507", "cd_municipio": "900001", "sg_uf": "AC",
    "nm_municipio": "Municipio Sintetico AC-1", "category": "breast_imaging",
    "age_bucket": "40-49", "sexo": "Feminino", "exposure": 284, "claim_count": 0,
    "observed_rate_per_1000": 0.0, "predicted_rate_per_1000": 0.6,
    "predicted_expected_events": 0.1704,
    "observed_evidence_type": "OBSERVED", "predicted_evidence_type": "MODEL_PREDICTED",
    "prediction_origin": "OOF_DEVELOPMENT", "model_id": "stratified_rate_benchmark",
    "model_version": "202507", "training_support_n": 24,
    "training_support_exposure": 852.0, "fallback_level": null,
    "out_of_support_flag": false, "dispersion_low": 0.48, "dispersion_high": 0.72
  }
]
```

The scoring contract fields (`prediction_origin`, `training_support_n`,
`training_support_exposure`, `fallback_level`, `out_of_support_flag`, `dispersion_low`,
`dispersion_high`) are nullable and filled as the scoring pipeline provides them.

### `GET /rankings`

Aggregates `potential` for the current period and ranks by predicted **expected events**, so
low-exposure municipalities are not pushed to the top by observed-rate noise.

| Query param | Type | Description |
|---|---|---|
| `level` | `city` \| `state` | grouping level, default `city` |
| `service` | string | optional service filter |
| `period` | string | optional period filter, defaults to the current period |
| `top_n` | int | keep the top N after ranking |
| `pareto` | bool | if true, return only the Pareto frontier |

`exposure` is counted once per (municipality, age bucket, sex) when no service is selected, so the same beneficiaries are not counted once per service.
`expected_events` is `sum(predicted_rate_per_1000 * exposure) / 1000`.
`observed_rate_per_1000` is `sum(claim_count) / sum(exposure) * 1000`.
`predicted_rate_per_1000` is the exposure-weighted mean of the cell predictions.
`measure` is `service_event_equivalents` when the aggregate spans services and
`service_expected_events` for a single service.
The Pareto frontier maximises both `observed_rate_per_1000` and `exposure`; every row carries a
`pareto` boolean whether or not `pareto=true`.

```json
[
  { "level": "city", "sg_uf": "AC", "cd_municipio": "900001",
    "nm_municipio": "Municipio Sintetico AC-1", "service": null,
    "measure": "service_event_equivalents", "exposure": 45231,
    "observed_rate_per_1000": 1.23, "predicted_rate_per_1000": 1.18,
    "expected_events": 53.37, "rank": 1, "pareto": true }
]
```

### `GET /plans`

Provisional (see the gate section). Returns **409** when the gate is closed.

| Query param | Type | Description |
|---|---|---|
| `period` | string | optional period filter |

```json
[
  { "period_code": "202507", "cd_municipio": "900001", "sg_uf": "AC",
    "nm_municipio": "Municipio Sintetico AC-1", "tier": "high", "score": 1.0, "rank": 1,
    "recommended_service": "biopsy_diagnostic",
    "rationale": "Synthetic prioritisation for frontend development.",
    "model_id": "stratified_rate_benchmark" }
]
```

### `GET /segments`

Municipality clusters.

| Query param | Type | Description |
|---|---|---|
| `period` | string | optional period filter |

```json
[
  { "period_code": "202507", "cd_municipio": "900001", "sg_uf": "AC", "cluster_id": 0,
    "cluster_label": "Baixa demanda", "feature_vector": { "municipality_index": 0 }, "exposure": 5000 }
]
```

### `GET /model`

Model cards. Numbers come from the frozen Artifact 7 evidence.

| Query param | Type | Description |
|---|---|---|
| `model_id` | string | optional, e.g. `stratified_rate_benchmark` |

```json
[
  { "model_id": "stratified_rate_benchmark", "display_name": "Stratified rate benchmark",
    "family": "benchmark", "role": "benchmark", "params": {},
    "selection_metric": "exposure_weighted_mae",
    "cv_train_mae": 0.3331, "cv_test_mae": 1.1023, "cv_mae_std": 0.4071,
    "train_validation_gap": 0.7692, "delta_vs_benchmark": 0.0,
    "selected": true, "recommended": true,
    "sealed_exposure_weighted_mae": 0.8088, "sealed_event_count_mae": 0.2371,
    "sealed_poisson_deviance": 10.0592, "sealed_mae": 4.4725, "sealed_rmse": 26.7646,
    "sealed_r2": 0.1065, "config_version": "202507" }
]
```

### `POST /datasets`

Scores and registers a new reference month from a V2-shaped CSV. Requires `X-API-Key`. The file
is a multipart upload whose columns are:

```
CD_MUNICIPIO_BENEFICIARIO, SG_UF_BENEFICIARIO, category, age_bucket, SEXO,
QT_BENEFICIARIO_ATIVO, claim_count, rate_per_1000, reference_month
```
(optional: `nm_municipio`, `rate_per_link`).

The file must hold a single `reference_month`. The month is validated (required columns, a single
month, numeric non-empty municipality codes, non-negative exposure, known state/service/age/sex, no
duplicate municipality x service x age x sex keys, no partner-confidential column). It is scored
with `src/final_model/scoring.py` using a rate table fit on the periods *before* the uploaded month
(the base rows already in the store, or the July V2 file when the data files are present), so the
model that scores a month never saw it. The scored month is written as a new period that
`GET /meta` lists. It becomes the current period when it is the latest reference month. An existing
period returns **409**.

Multipart fields: `file` (the CSV), and optional `label`, `source` (`ans` or `synthetic`),
`model_version` and `prediction_origin`.

`prediction_origin` defaults from the month's own `reference_month`: the out-of-time test window
`202508`–`202512` is scored `OUT_OF_TIME` and every other month `OPERATIONAL`. Send the field
explicitly to override either way.

Response `201`:

```json
{ "period_code": "202508", "rows_ingested": 19880 }
```

Errors are readable and name the column, the row and the rule: `401` missing or wrong key, `409`
period already exists, `422` for a missing column, more than one `reference_month`, a negative or
non-numeric exposure, an unknown state/service/age/sex, duplicate keys, a `sealed_holdout` row, a
partner-confidential column, an invalid `source` or `prediction_origin`, or an unreadable CSV.

The same validation, scoring and write is available as a CLI:

```bash
pixi run -e dashboard-load dashboard-upload-month path/to/month.csv
```

The CLI takes the same optional flags (`--label`, `--source`, `--model-version`,
`--prediction-origin`) and applies the same default origin.

---

## Error format

FastAPI's standard body applies: `{ "detail": ... }`. The one exception is the gated `/plans`
response documented above, which adds a top-level `gate` object.

## Local development

```bash
pixi run -e dashboard dashboard-migrate   # create the schema
pixi run -e dashboard dashboard-seed      # load model cards and the synthetic fixture
pixi run -e dashboard dashboard-dev       # uvicorn on http://127.0.0.1:8000
pixi run -e dashboard dashboard-test      # pytest against in-memory SQLite
pixi run -e dashboard dashboard-bundle-art7    # refresh the committed Artifact 7 snapshot
pixi run -e dashboard-load dashboard-load-neon # load the real scored rows
pixi run -e dashboard-load dashboard-upload-month path/to/month.csv # load one new month
```

The `dashboard` environment carries the scoring stack (`pandas`, `numpy`, `scipy`,
`scikit-learn`) alongside FastAPI, SQLAlchemy, psycopg and pydantic, because `POST /datasets`
scores the uploaded month on the request path. A dashboard-only deployment must therefore also
ship `src/final_model` and `src/evaluation`, which `app/ingest.py` adds to `sys.path`. The heavier
`dashboard-load` environment is the same feature used for the one-off loader.

With no `DATABASE_URL`, the app uses a local SQLite file and seeds itself on startup, so the
frontend has a working API with the synthetic fixture out of the box. Outside `local`/`test`,
`DATABASE_URL` and `DASHBOARD_API_KEY` are required and the app refuses to start without them.
Interactive docs (`/docs`, `/redoc`) are disabled outside `local`/`test`. Set `ALLOWED_ORIGINS`
to the frontend origin, for example `http://localhost:3000`.
