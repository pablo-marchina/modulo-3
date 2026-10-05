# Dashboard backend

FastAPI service that serves the dashboard frontend. The contract lives in `dashboard/API.md`.

## Environment

The backend runs in its own pixi environment, so the notebook environment is untouched:

```bash
pixi install -e dashboard
```

The served `dashboard` environment is minimal: FastAPI, uvicorn, pydantic, pydantic-settings,
SQLAlchemy, psycopg, Alembic, pytest and httpx, defined under `[feature.dashboard]`. It opts
out of the notebook stack with `no-default-feature`, so pandas and scikit-learn stay out of a
serverless bundle. The heavier `dashboard-load` environment carries the one-off loader.

## Configuration

Copy `dashboard/backend/.env.example` to `dashboard/backend/.env` and fill in the values.
The Neon connection string lives **only** in that `.env` locally and in Vercel's environment
settings when deployed; it is never committed. `.env` and `*.db` are git-ignored.

Without `DATABASE_URL`, the app falls back to a local SQLite file
(`dashboard/backend/dashboard_local.db`) and seeds itself on startup with the synthetic fixture.

## Tasks

```bash
pixi run -e dashboard dashboard-migrate   # alembic upgrade head
pixi run -e dashboard dashboard-seed      # model cards (real) + synthetic fixture
pixi run -e dashboard dashboard-dev       # uvicorn --reload on 127.0.0.1:8000
pixi run -e dashboard dashboard-test      # pytest, in-memory SQLite
pixi run -e dashboard dashboard-bundle-art7    # refresh the committed Artifact 7 snapshot
pixi run -e dashboard-load dashboard-load-neon # load the real scored rows
```

## Deploy (Vercel)

The FastAPI app deploys as a single Vercel Python function from `dashboard/backend`. Set the
Vercel project's **Root Directory** to `dashboard/backend`; Vercel detects the `app` in
`app/main.py` through the FastAPI preset. `vercel.json` pins the function region to `gru1`
(São Paulo, close to the Neon `sa-east-1` project) and `maxDuration` to 60s.

Set these environment variables in the Vercel project (Production), never in git:

```bash
DATABASE_URL=postgresql://...@...neon.tech/neondb?sslmode=require   # Neon, pooled endpoint
DASHBOARD_API_KEY=<shared secret for POST /datasets>
ALLOWED_ORIGINS=https://<frontend-url>        # comma-separated; the deployed frontend origin
ENVIRONMENT=production
DASHBOARD_MODE=public                          # public reads Neon only
```

Deploy with the Vercel CLI:

```bash
vercel deploy --prod --token <VERCEL_TOKEN>    # run from dashboard/backend, or set Root Directory
```

`GET /health` runs `select 1`, so it is also the keep-alive target: an external monitor
(UptimeRobot) pings `https://g03-dashboard-api.vercel.app/health` every 5 minutes so the Vercel
function and the Neon compute (which scales to zero after 5 minutes of inactivity on the Free
plan) stay warm.

- Monitor: UptimeRobot `G03 dashboard API` (id `804172924`), HTTP, `300s` interval, owner
  `@matheus.almeida`.

The ART-7 inputs (gate status and model cards) are read live from `ART7_RESULTS_DIR`, which
defaults to the repository's `assets/model_comparison/results/`. When that directory is absent,
as in a deployment that ships only `dashboard/`, the backend falls back to the committed
snapshot under `app/data/`, regenerated with `dashboard-bundle-art7`.

Regenerate the synthetic fixture after editing its builder:

```bash
pixi run -e dashboard python dashboard/backend/app/fixtures/build_synthetic_fixture.py
```

## Layout

```
app/
  main.py             create_app, CORS, gate exception handler, /health
  config.py           pydantic-settings
  db.py               engine, session, Base
  art7.py             resolves the live vs bundled Artifact 7 inputs
  domain.py           canonical domains (evidence types, origins, age order, states)
  models.py           periods, model_card, potential, segments, plan_city
  schemas.py          response and request models
  deps.py             session dependency, API-key and gate dependencies
  gates.py            release/holdout gate
  confidentiality.py  PARTNER_CONFIDENTIAL guard
  seed.py             loads real model cards + synthetic fixture
  routers/            meta, potential, rankings, plans, segments, model, datasets
  fixtures/           synthetic_202507.json (+ builder)
  data/               committed Artifact 7 snapshot (gate + model cards)
load_neon.py          one-off loader of the scored rows into Neon
alembic/              migrations
scripts/              bundle_art7_inputs.py
tests/                pytest suite, one test per acceptance criterion
```

## Data notes

`potential` rows carry an observed value and a predicted value, each with its own evidence
type (`OBSERVED`, `OBSERVED_DERIVED`, `MODEL_PREDICTED`, `POST_STRATIFIED`,
`SCENARIO_ALLOCATED`). Sealed-holdout rows are part of the display and are marked
`prediction_origin = "SEALED_HOLDOUT"`. Cross-service aggregates are labelled
`service_event_equivalents`, never "patients".

## PARTNER_CONFIDENTIAL rule

Nothing derived from the partner's market-share export may ever be loaded into Neon. The guard
in `app/confidentiality.py` refuses the columns `MARKET_SHARE_PCT`, `MARKET_SHARE_PCT_INT`,
`CD_CNES`, `NM_ESTABELECIMENTO_SAUDE`, and any source path under `data/raw/partner/`,
`data/interim/market_share_*` or `data/interim/market_structure_*`. `POST /datasets` also
rejects `source = "partner"`. This is covered by tests and documented in `dashboard/API.md`.
