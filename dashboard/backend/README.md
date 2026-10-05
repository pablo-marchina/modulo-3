# Dashboard backend

FastAPI service that serves the dashboard frontend. The contract lives in `dashboard/API.md`.

## Environment

The backend runs in its own pixi environment, so the notebook environment is untouched:

```bash
pixi install -e dashboard
```

The served `dashboard` environment carries FastAPI, uvicorn, pydantic, pydantic-settings,
SQLAlchemy, psycopg, Alembic, pytest and httpx, defined under `[feature.dashboard]`, plus the
scoring stack (`pandas`, `numpy`, `scipy`, `scikit-learn`, `python-multipart`) because
`POST /datasets` scores the uploaded month on the request path. It opts out of the notebook
stack with `no-default-feature`. A dashboard-only deployment must also ship `src/final_model`
and `src/evaluation`. The `dashboard-load` environment is the same feature, used for the one-off
loader and the load check.

## Configuration

Copy `dashboard/backend/.env.example` to `dashboard/backend/.env` and fill in the values.
The Neon connection string lives **only** in that `.env` locally and in Vercel's environment
settings when deployed; it is never committed. `.env` and `*.db` are git-ignored.

Without `DATABASE_URL`, the app falls back to a local SQLite file
(`dashboard/backend/dashboard_local.db`) and seeds itself on startup with the synthetic fixture.

### `DASHBOARD_MODE`

Two modes select where the backend reads from:

- `public` reads Neon only. This is the deployed mode: a Vercel container has no laptop files.
- `local` may additionally read the provider files under `outputs/` on the developer's machine.

Production forces `public` (`app/config.py`): any other value is rejected when the app starts, so
a deployment can never depend on a file that is not there.

## Run locally

```bash
pixi install -e dashboard
cp dashboard/backend/.env.example dashboard/backend/.env   # optional; see Configuration
pixi run -e dashboard dashboard-migrate   # create the schema (SQLite by default)
pixi run -e dashboard dashboard-seed      # real model cards + synthetic July fixture
pixi run -e dashboard dashboard-dev       # uvicorn --reload on http://127.0.0.1:8000
```

With no `DATABASE_URL`, the server seeds the synthetic fixture and serves it; open
http://127.0.0.1:8000/docs for the interactive API. To serve the real July rows instead, load them
first (the loader needs the git-ignored interim data), then run the load check:

```bash
pixi run -e dashboard-load dashboard-load-neon    # real scored rows into the store
pixi run -e dashboard-load dashboard-load-check   # served predictions == the D4 prediction base
```

Run the data-free test suite (CI runs the same command; it reads no project data):

```bash
pixi run -e dashboard dashboard-test
```

## Tasks

```bash
pixi run -e dashboard dashboard-migrate   # alembic upgrade head
pixi run -e dashboard dashboard-seed      # model cards (real) + synthetic fixture
pixi run -e dashboard dashboard-dev       # uvicorn --reload on 127.0.0.1:8000
pixi run -e dashboard dashboard-test      # pytest, data-free
pixi run -e dashboard dashboard-bundle-art7     # refresh the committed Artifact 7 snapshot
pixi run -e dashboard-load dashboard-load-neon  # load the real scored rows
pixi run -e dashboard-load dashboard-load-check # served predictions == the D4 prediction base
pixi run -e dashboard-load dashboard-upload-month path/to/month.csv # load one new month
```

The ART-7 inputs (gate status and model cards) are read live from `ART7_RESULTS_DIR`, which
defaults to the repository's `assets/model_comparison/results/`. When that directory is absent,
as in a deployment that ships only `dashboard/`, the backend falls back to the committed
snapshot under `app/data/`, regenerated with `dashboard-bundle-art7`.

Regenerate the synthetic fixture after editing its builder:

```bash
pixi run -e dashboard python dashboard/backend/app/fixtures/build_synthetic_fixture.py
```

## Deploy (Vercel)

The FastAPI app deploys as a single Vercel Python function from `dashboard/backend`. Set the
Vercel project's **Root Directory** to `dashboard/backend`; Vercel detects the FastAPI `app` in
`app/main.py`. `vercel.json` pins the function region to `gru1` (São Paulo, next to the Neon
`sa-east-1` project) and `maxDuration` to 60s.

Set these environment variables in the Vercel project (Production), never in git:

```bash
DATABASE_URL=<Neon pooled connection string, sslmode=require>
# Shared secret required by POST /datasets through the X-API-Key header
DASHBOARD_API_KEY=your-api-key
ALLOWED_ORIGINS=<comma-separated frontend origins>
ENVIRONMENT=production
DASHBOARD_MODE=public
```

Deploy with the Vercel CLI:

```bash
vercel deploy --prod --token <VERCEL_TOKEN>    # run from dashboard/backend
```

`GET /health` runs `select 1`, so it is also the keep-alive target: an external monitor
(UptimeRobot, id `804172924`, a 5-minute interval) pings
`https://g03-dashboard-api.vercel.app/health` so the Neon compute, which scales to zero after 5
minutes of inactivity on the Free plan, stays warm. The keep-alive ping does not guarantee Vercel
keeps the function instance warm. Everything the API serves comes from Neon; data reaches Neon
through `load_neon.py`, never through git.

## Data classes

Every artifact and every endpoint output belongs to one of three classes. The canonical,
per-artifact description is §4.1.8 of `documents/documentation.md`; in short:

- **PUBLIC_ACADEMIC** -- built from public ANS data (the census, the model outputs). May be
  deployed publicly; this is the only class the public dashboard serves.
- **PROJECT_INTERNAL** -- internal working data that is not partner-derived. Stays in the team's
  domain.
- **PARTNER_CONFIDENTIAL** -- anything built from the partner's market-share export: never in
  git, never deployed publicly, and no provider names in any committed report.

The backend only ever serves PUBLIC_ACADEMIC rows, enforced by the rule below.

## Layout

```
app/
  main.py             create_app, CORS, gate exception handler, /health
  config.py           pydantic-settings
  db.py               engine, session, Base
  art7.py             resolves the live vs bundled Artifact 7 inputs
  domain.py           canonical domains (evidence types, origins, age order, states)
  models.py           periods, model_card, potential, segments, plan_mix
  schemas.py          response and request models
  deps.py             session dependency, API-key and gate dependencies
  gates.py            release gate, per-slice census-support gate
  planstrat.py        Potential x PlanMix profile join, stratum support, gate figures
  confidentiality.py  PARTNER_CONFIDENTIAL guard
  ingest.py           shared validate/score/write for a new month (endpoint and CLI)
  seed.py             loads real model cards + synthetic fixture
  routers/            meta, potential, rankings, plans, segments, model, datasets
  fixtures/           synthetic_202507.json (+ builder)
  data/               committed Artifact 7 snapshot (gate + model cards)
load_neon.py          loader: real scored rows + the D4 prediction-base reader
upload_month.py       CLI to load one new reference month (shares app/ingest.py)
alembic/              migrations
scripts/              bundle_art7_inputs.py
tests/                pytest suite: endpoint contract, gates, loader, prediction-base load check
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
