# Dashboard API contract (ART-8, #185)

Co-authored with Victoria. This document is the frozen contract between the backend and the
ART-8 frontend. Change it in the same merge request as the code, and announce the change to
Victoria before merging.

Base URL is the deployment root. Endpoints are served without a prefix (`/meta`, `/potential`,
...). Interactive schema is available at `/docs` and `/openapi.json`.

## Data sources

The API is backed by Postgres (Neon). Table `model_card` is seeded from the frozen ART-7
evidence (`assets/model_comparison/results/unified_development_model_comparison_202507.json`
and `sealed_holdout_lock_202507.json`). Table `potential` is loaded from the canonical July
2025 V2 table by `dashboard/backend/load_neon.py` (`pixi run -e dashboard-load
dashboard-load-neon`), keeping development rows only — `sealed_holdout` rows never reach Neon.
Tables `segments` and `plan_city` are still seeded from the **synthetic** fixture
(`dashboard/backend/app/fixtures/synthetic_202507.json`) until issues #176–#180 and #183 land.
The fixture is clearly labelled `"synthetic": true`.

The real `potential` grain mirrors the canonical V2 table
(`data/interim/modeling_dataset_v2_202507.csv`): one row per
(municipality × service category × age bucket × sex).

The ART-7 inputs are read live from `ART7_RESULTS_DIR` when that directory contains the frozen
comparison and holdout lock (default: the repository's `assets/model_comparison/results/`).
When it does not — for example in a deployment that ships only `dashboard/` — the backend falls
back to the committed snapshot under `dashboard/backend/app/data/`, generated with
`pixi run -e dashboard dashboard-bundle-art7`. The gate and the model cards come from the same
source, so the two never disagree.

## Evidence types

`evidence_type` distinguishes how a value was obtained, per risk R10:

| Value | Meaning |
|---|---|
| `observed` | a real claim count for that cell in the reference month |
| `predicted` | a model estimate for that cell |
| `proxy` | a derived value, e.g. a utilization rate that is not a literal patient count |

## Measures and terminology

The target is an observed claims-based utilization rate, never a literal patient count.
Endpoints never sum across services into a figure called "patients". Any aggregate that spans
services is reported under `measure = "service_event_equivalents"`; a per-service aggregate uses
`measure = "service_rate_per_1000"`. The rule is enforced by tests.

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

## The release/holdout gate

`GET /plans` is served only when the ART-7 release gate is open. The gate opens when **both**
hold:

1. `assets/model_comparison/results/art7_release_manifest_202507.json` exists, and
2. `assets/model_comparison/results/sealed_holdout_lock_202507.json` has
   `holdout_decision.status == "final"`.

When the gate is closed, `GET /plans` returns **409** with:

```json
{
  "detail": "plans are gated",
  "gate": { "open": false, "reason": "art7 release manifest is missing" }
}
```

The current gate status is always available from `GET /meta` → `gate`.

## Sealed holdout

Rows whose `split` is `sealed_holdout` are **never** returned by any endpoint, regardless of
the gate. The one-shot sealed-holdout discipline from Artifact 7 is preserved end to end.

## Authentication

- `GET` endpoints are open on the internal network.
- `POST /datasets` requires the header `X-API-Key: <DASHBOARD_API_KEY>`. Missing or wrong key
  returns **401**; if the server has no key configured it returns **503**.

---

## Endpoints

### `GET /health`

Liveness and database readiness probe. Returns `degraded` (still HTTP 200) when the database
is unreachable.

```json
{ "status": "ok", "environment": "local" }
```

### `GET /meta`

Everything the frontend needs to build its filters.

```json
{
  "periods": [
    { "period_code": "202507", "label": "July 2025 (synthetic)",
      "reference_month": "2025-07-01", "source": "synthetic", "is_current": true }
  ],
  "services": ["biopsy_diagnostic", "breast_imaging", "hormonal_targeted_therapy",
               "other_procedural", "radiotherapy"],
  "ufs": ["AC", "AM", "PA"],
  "age_buckets": ["<40", "40-49", "50-59", "60-69"],
  "sexes": ["Feminino", "Masculino"],
  "evidence_types": ["observed", "proxy"],
  "models": ["decision_tree", "gradient_boosting", "hgb_poisson", "poisson_regression",
             "random_forest", "stratified_rate_benchmark"],
  "gate": { "open": true, "reason": "release manifest present and sealed holdout decision is final" }
}
```

### `GET /potential`

Filtered rows at the (municipality × service × age bucket × sex) grain. Sealed rows excluded.

| Query param | Type | Description |
|---|---|---|
| `period` | string | `period_code`, e.g. `202507` |
| `uf` | string | two-letter state code |
| `municipality` | string | `cd_municipio` |
| `service` | string | `category` |
| `age` | string | `age_bucket` |
| `sex` | string | `sexo` |
| `evidence_type` | string | `observed`, `predicted` or `proxy` |
| `limit` | int | default 25000, max 100000 |

The response always carries an `X-Total-Count` header with the number of matching rows before
`limit` is applied, so the caller can detect truncation.

```json
[
  {
    "period_code": "202507", "cd_municipio": "900001", "sg_uf": "AC",
    "nm_municipio": "Municipio Sintetico AC-1", "category": "breast_imaging",
    "age_bucket": "40-49", "sexo": "Feminino", "exposure": 284, "claim_count": 0,
    "observed_rate_per_1000": 0.0, "predicted_rate_per_1000": 0.0,
    "evidence_type": "proxy", "model_id": "stratified_rate_benchmark"
  }
]
```

### `GET /rankings`

Aggregates `potential` and ranks by observed rate. Sealed rows excluded.

| Query param | Type | Description |
|---|---|---|
| `level` | `city` \| `state` | grouping level, default `city` |
| `service` | string | optional service filter |
| `period` | string | optional period filter |
| `top_n` | int | keep the top N after ranking |
| `pareto` | bool | if true, return only the Pareto frontier |

`observed_rate_per_1000` is `sum(claim_count) / sum(exposure) × 1000`.
`predicted_rate_per_1000` is the exposure-weighted mean of the cell predictions.
`measure` is `service_event_equivalents` when the aggregate spans services (`service` omitted)
and `service_rate_per_1000` when a single service is requested.
The Pareto frontier maximises both `observed_rate_per_1000` and `exposure`; every row carries a
`pareto` boolean whether or not `pareto=true`.

```json
[
  { "level": "city", "sg_uf": "AC", "cd_municipio": "900001",
    "nm_municipio": "Municipio Sintetico AC-1", "service": null,
    "measure": "service_event_equivalents", "exposure": 45231,
    "observed_rate_per_1000": 1.23, "predicted_rate_per_1000": 1.18, "rank": 1, "pareto": true }
]
```

### `GET /plans`

Prioritised city plan. **Gated** (see above). Returns **409** when the gate is closed.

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

Model cards. Numbers come from the frozen ART-7 evidence.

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

Registers a new month. Requires `X-API-Key`. Rejects partner columns, `source = "partner"`,
and `sealed_holdout` rows. A period that already exists returns **409**.

Request:

```json
{
  "period_code": "202508",
  "label": "August 2025",
  "reference_month": "2025-08-01",
  "source": "ans",
  "rows": [
    { "cd_municipio": "900001", "sg_uf": "AC", "category": "breast_imaging",
      "age_bucket": "40-49", "sexo": "Feminino", "exposure": 120, "claim_count": 3,
      "observed_rate_per_1000": 25.0, "predicted_rate_per_1000": 23.4,
      "evidence_type": "observed", "model_id": "stratified_rate_benchmark" }
  ]
}
```

Response `201`:

```json
{ "period_code": "202508", "rows_ingested": 1 }
```

Errors: `401` missing/wrong key, `409` period exists or conflicting grain, `422` forbidden
column, `source` outside `ans`/`synthetic`, sealed row, duplicate grain in the payload,
invalid `period_code`/`sg_uf`/`evidence_type`, or a malformed row.

Request constraints: `period_code` is exactly six digits, `source` is `ans` or `synthetic`,
`sg_uf` is two uppercase letters, and `evidence_type` is `observed`, `predicted` or `proxy`.

---

## Error format

FastAPI's standard body applies: `{ "detail": ... }`. The one exception is the gated `/plans`
response documented above, which adds a top-level `gate` object.

## Local development

```bash
pixi run -e dashboard dashboard-migrate   # create the schema
pixi run -e dashboard dashboard-seed      # model cards (+ synthetic fixture outside real data)
pixi run -e dashboard dashboard-dev       # uvicorn on http://127.0.0.1:8000
pixi run -e dashboard dashboard-test      # pytest against in-memory SQLite
pixi run -e dashboard dashboard-bundle-art7    # refresh the committed ART-7 snapshot
pixi run -e dashboard-load dashboard-load-neon # load the real July development rows
```

The `dashboard` environment is deliberately minimal (FastAPI, SQLAlchemy, psycopg, pydantic) so
a deployed serverless function stays light; `pandas` and `scikit-learn` live only in the
`dashboard-load` environment, which the one-off loader needs. The served request path never
imports them.

With no `DATABASE_URL`, the app uses a local SQLite file and seeds itself on startup, so the
frontend has a working API with the synthetic fixture out of the box. Outside `local`/`test`,
`DATABASE_URL` and `DASHBOARD_API_KEY` are required and the app refuses to start without them.
Interactive docs (`/docs`, `/redoc`) are disabled outside `local`/`test`.
