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
served. Operator and plan identifiers come exclusively from the public ANS beneficiary census
(parashares), which carries no partner market share; no partner identifier is exposed by any
endpoint.

## The gates

Two gates are graded independently.

**Release gate** (provisional). `GET /plans` opens only when both hold:

1. `assets/model_comparison/results/art7_release_manifest_202507.json` exists, and
2. `assets/model_comparison/results/sealed_holdout_lock_202507.json` has
   `holdout_decision.status == "final"`.

While the release gate is closed the plans layer is `BLOCK`ed. A closed release gate is
`BLOCK`, never `WARN`: serving post-stratified rows before Artifact 7 is signed off is not a
presentation decision. `/health` and the other read endpoints stay open.

**Census-support gate** (per request). A *thin* stratum is one backed by fewer than
`MIN_CENSUS_SUPPORT` (30) census members. On 202507 the census exposure equals the V2 exposure in
every stratum, so a plan's share of its stratum is exact; what varies is how many members back it.
The gate grades the **share of served exposure that sits in thin strata**, not the count of thin
strata: 70% of the 202507 strata are thin but they hold only 1.1% of the exposure, so a count rule
warns almost always and says nothing. The threshold lives in a versioned config
(`domain.PLANS_GATE_CONFIG_VERSION`, `PLANS_THIN_EXPOSURE_SHARE_MAX`).

| Status | Condition |
|---|---|
| `PASS` | no thin stratum, or thin strata carry at most 5% of the served exposure |
| `WARN` | thin strata carry more than 5% of the served exposure; the reason states how many strata and what share |
| `BLOCK` | no plan mix loaded for the period, or the requested slice matches no stratum |

The gate is graded on the slice the request actually asks for, not on the period as a whole, so
filtering to a well-supported municipality can pass while the unfiltered period warns. The
endpoint still returns **200** with `available: false` when the layer is blocked, so a client can
render the reason and its filters instead of a bare error.

The release gate remains at `GET /meta` -> `gate`; the per-layer statuses (including the plans
layer for the whole current period) are at `GET /meta` -> `gates`.

## Authentication

The dashboard is not public. Every data endpoint requires an authenticated account; only
`GET /health`, `POST /auth/login` and `POST /auth/logout` are open.

- **Login.** `POST /auth/login` takes `{ "email", "password" }` and, on success, sets a signed,
  `HttpOnly`, `SameSite=Lax` session cookie (`Secure` in production) and returns the user. A wrong
  email or password returns **401** with one message, so the response does not reveal which
  accounts exist. There is no public signup; accounts are created with the
  `dashboard-create-user` CLI.
- **Session.** Every other request carries the session cookie. A missing, forged or expired
  session returns **401** with `WWW-Authenticate: Bearer`. `GET /auth/me` returns
  `{ email, name, role }`. The session lifetime is `AUTH_SESSION_TTL_SECONDS` (default 8 hours).
- **Logout revokes the token.** `POST /auth/logout` clears the cookie and bumps the account's
  `session_version`, so a token already captured stops working immediately instead of staying valid
  for the rest of its lifetime. The version is signed into each token and checked on every request.
- **Login throttling.** Ten consecutive failures lock the account for 15 minutes; the lock is stored
  on the user row so it works on a serverless deployment with no shared memory. Every refusal (wrong
  email, inactive account, wrong password, locked account) returns the same **401** and runs the
  password hash, so neither the message nor the response time reveals whether an email exists.
- **Roles.** `admin` may upload; `viewer` is read-only and gets **403** on uploads.
- **`POST /datasets`.** Requires an `admin` session **or** the shared header
  `X-API-Key: <DASHBOARD_API_KEY>` (for scripts). No session and no valid key is **401**; a `viewer`
  session is **403**.

---

## Endpoints

### `POST /auth/login`

Body `{ "email", "password" }`. On success sets the session cookie and returns
`{ "email", "name", "role" }`; **401** on a wrong email, a wrong password or an inactive account.
The dashboard frontend posts here from `/login` (through its `/api` rewrite).

```json
{ "email": "someone@inteli.edu.br", "name": "Someone", "role": "admin" }
```

### `POST /auth/logout`

Clears the session cookie and revokes the token by bumping the account's `session_version`. Always
**204**, even without a session.

### `GET /auth/me`

Returns the signed-in account (`{ "email", "name", "role" }`), or **401** without a session.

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
            "provisional": true },
  "gates": {
    "plans": { "status": "PASS", "available": true,
               "reason": "2787 of 3976 served strata rest on fewer than 30 census members but carry only 1.1% of the served exposure (at most 5%)" }
  }
}
```

`gate` is the release gate in the #185 contract shape. `gates.plans` adds the plans layer for the
whole current period without breaking that shape. The operator and plan filter vocabulary is not
in `/meta` (thousands of plan codes would make every view's payload heavy); it is at
`GET /plans/filters`.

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
`limit` is applied, so the caller can detect truncation. CORS exposes that header, so a browser
can read it across origins.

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

Post-stratified potential: every modelled cell expanded to the operator and plan grain from the
public census, with the plan's share of its stratum. Always **200**; the envelope's `available`
and `gate` say whether the slice may be shown.

| Query param | Type | Description |
|---|---|---|
| `period` | string | optional period filter, e.g. `202507` |
| `municipality` | string, repeatable | `cd_municipio` filter |
| `uf` | string | `sg_uf` filter |
| `service` | string, repeatable | `category` filter, e.g. `biopsy_diagnostic` |
| `age_bucket` | string, repeatable | e.g. `40-49` |
| `sex` | string, repeatable | `M` or `F` |
| `cd_operadora` | string, repeatable | operator filter, e.g. `OP001` |
| `cd_plano` | string, repeatable | plan filter, e.g. `PL0001` |
| `limit` | int | 1..5000, default 200 |
| `offset` | int | default 0 |

An unknown `cd_operadora` or `cd_plano` returns **422** rather than an empty page, so a typo is
distinguishable from a slice that legitimately has no rows. More than 200 filter values returns
**422** as well.

```json
{
  "available": true,
  "gate": { "status": "PASS", "available": true,
            "reason": "2787 of 3976 served strata rest on fewer than 30 census members but carry only 1.1% of the served exposure (at most 5%)" },
  "counted_services": ["biopsy_diagnostic", "breast_imaging", "hormonal_targeted_therapy",
                       "other_procedural", "radiotherapy"],
  "operator_scope": "AGGREGATE",
  "plan_scope": "AGGREGATE",
  "coverage": { "rule": "DROP", "modelled_strata": 3976, "uncovered_strata": 0, "dropped_rows": 0 },
  "totals": { "exposure": 2016477.0, "predicted_expected_events": 25436.2 },
  "total": 616950, "limit": 200, "offset": 0,
  "rows": [
    { "period_code": "202507", "cd_municipio": "130260", "sg_uf": "PA", "nm_municipio": "Belem",
      "cd_operadora": "000582", "cd_plano": "436525019", "modalidade": "Ambulatorial",
      "category": "biopsy_diagnostic", "sexo": "Feminino", "age_bucket": "40-49",
      "exposure": 1.0, "predicted_expected_events": 0.000219,
      "predicted_evidence_type": "POST_STRATIFIED", "model_version": "202507",
      "support_n": 35049, "support_level": "ADEQUATE" }
  ]
}
```

`counted_services` names the basket the figures cover: all five when no `service` was requested,
otherwise exactly the subset. Without it a client cannot label a figure, and "total" is ambiguous
between one service and all five.

`operator_scope` and `plan_scope` are `AGGREGATE` when the filter was absent and `SELECTED` when
values were given, so a client can tell a basket-wide figure from a single operator's without
inferring it from the row count.

`totals` is the basket figure, so a client does not page 600k rows to add them up or
deduplicate the exposure the rows repeat. `totals.exposure` is counted once per (municipality,
sex, age bucket); `totals.predicted_expected_events` is summed over the counted services and the
selected plans. With every service and no operator/plan filter, `totals.exposure` equals any
single service's exposure and does not grow with the basket.

`exposure` and `predicted_expected_events` are the cell's values multiplied by the plan's
`share`, so they are the figures attributable to that plan rather than a second, plan-wide
estimate. Rates stay on the profile and are not restated per plan: with a mean stratum share of
`0.2` a 5-plan stratum would otherwise print a per-1000 rate that reads as a real disease rate.

`support_n` and `support_level` travel with every row so a client can badge individual rows
without re-deriving the slice. `total` is the post-stratified row count for the slice, not the
number of profiles behind it.

`model_version` is the model card behind the profile, so every value is traceable to the model
that produced it.

### `GET /plans/filters`

The operators and plans present in a period's loaded mix, so a client can populate the
`cd_operadora`/`cd_plano` filters without `/meta` carrying thousands of plan codes. Optional
`period` param; defaults to the latest period with a mix.

```json
{ "operators": ["000582", "000701"], "plans": ["111", "222", "436525019"] }
```

### Coverage rule

The census does not line up with the modelled strata one-to-one, so a rule is required rather
than left to the implementation. The rule is **DROP**: a stratum the census does not cover has no
share to distribute, so it is left out of the expansion instead of being back-filled with a
municipality-level or national share. A fabricated share would be indistinguishable from a
measured one in the response, and the whole point of carrying `support_n` per row is that a
reader can see how thin the evidence is. Dropping keeps every served row traceable to a census
count.

The alternative, BLOCK, was rejected: the real census covers every modelled stratum once
`FAIXA_ETARIA` is mapped onto the V2 buckets, so a block would be a rule that never fires and
would still need a fallback for a future month.

`coverage` reports the rule's effect rather than merely applying it, so a partial month is
visible instead of silently shorter:

| Field | Meaning |
|---|---|
| `rule` | the rule in force, currently `DROP` |
| `modelled_strata` | distinct (municipality, sex, age bucket) cells in the slice |
| `uncovered_strata` | of those, how many have no census mix |
| `dropped_rows` | modelled cells removed by the rule |

`dropped_rows` counts modelled cells lost: an uncovered stratum has no plans in the mix, so no
post-stratified row could have been built from it even in principle.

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

Scores and registers a new reference month from a V2-shaped CSV. Requires an `admin` session or the
`X-API-Key` header (for scripts). The file is a multipart upload whose columns are:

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

Errors are readable and name the column, the row and the rule: `401` no session and no valid key,
`403` a `viewer` session, `409` period already exists, `422` for a missing column, more than one `reference_month`, a negative or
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
