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
stack with `no-default-feature`. The `dashboard-load` environment is the same feature, used for
the one-off loader and the load check.

The **public deployment does not ship the scoring stack nor `src/`**: uploads are off there and
`POST /datasets` answers `503` (see *Deploy*). `requirements.txt` pins only the light runtime
deps to the versions in `pixi.lock` on Python 3.14, so the serverless bundle stays small.

## Configuration

Copy `dashboard/backend/.env.example` to `dashboard/backend/.env` and fill in the values.
The Neon connection string lives **only** in that `.env` locally and in Vercel's environment
settings when deployed; it is never committed. `.env` and `*.db` are git-ignored.

Without `DATABASE_URL`, the app falls back to a local SQLite file
(`dashboard/backend/dashboard_local.db`) and seeds itself on startup with the synthetic fixture.

### Authentication

Every data endpoint requires a signed-in account; only `/health`, `/auth/login` and
`/auth/logout` are open. Accounts live in the `users` table and are created out of band — there is
no public signup:

```bash
pixi run -e dashboard dashboard-create-user someone@inteli.edu.br --role admin
pixi run -e dashboard dashboard-create-user viewer@inteli.edu.br --name "Jane Doe"
```

The password is prompted (hidden) by default and must be at least 8 characters; `--password` is
still accepted for scripting but stays in the shell history, so the prompt is preferred. Set
`AUTH_SESSION_SECRET` to a private value (`openssl rand -hex 32`): the app refuses to start with the
development fallback whenever the database is not SQLite, so a deploy that loses the variable fails
closed instead of accepting forgeable sessions. A login is throttled after ten consecutive failures
(15-minute lock), and logout bumps a per-account `session_version` so a captured token is revoked.

To log in on a fresh production database before the CLI is reachable, set `BOOTSTRAP_ADMIN_EMAIL`
and `BOOTSTRAP_ADMIN_PASSWORD`; the first admin is created on startup when the table is empty.
**Remove both variables after the first login**, so the bootstrap password is no longer a live
credential. Graders and instructors need accounts too; share the credentials privately (not in the
repository, not in an issue) and never commit them.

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
pixi run -e dashboard dashboard-create-user someone@inteli.edu.br --role admin # create an account
```

## Deploy (Vercel)

The FastAPI app deploys as a single Vercel Python function from `dashboard/backend`. Set the
Vercel project's **Root Directory** to `dashboard/backend`; Vercel detects the `app` in
`app/main.py` through the FastAPI preset. `vercel.json` pins the function region to `gru1`
(São Paulo, close to the Neon `sa-east-1` project) and `maxDuration` to 60s.

Set these environment variables in the Vercel project (Production), never in git:

```bash
DATABASE_URL=<Neon pooled connection string, sslmode=require>
# Shared secret required by POST /datasets (X-API-Key header)
DASHBOARD_API_KEY=your-api-key
# HMAC key for the session cookie; required in production (openssl rand -hex 32)
AUTH_SESSION_SECRET=changeme
# The first admin, created on startup while the users table is empty (then remove both)
BOOTSTRAP_ADMIN_EMAIL=someone@inteli.edu.br
BOOTSTRAP_ADMIN_PASSWORD=changeme
# Comma-separated list; the deployed frontend origin
ALLOWED_ORIGINS=https://<frontend-url>
ENVIRONMENT=production
DASHBOARD_MODE=public
# Uploads are off in the public deployment, so /datasets answers 503. Setting ENABLE_UPLOADS=true
# would serve POST /datasets, but only if the bundle also ships the scoring stack and src/.
ENABLE_UPLOADS=false
```

Run the migrations **against the deployment database before deploying the new code**, so the
schema is in place when the function starts (the bootstrap admin runs in the FastAPI lifespan and
fails at startup if a table is missing):

```bash
pixi run -e dashboard-load dashboard-migrate   # with DATABASE_URL pointing at the Neon database
```

Then deploy with the Vercel CLI:

```bash
vercel deploy --prod --token <VERCEL_TOKEN>    # run from dashboard/backend, or set Root Directory
```

`GET /health` runs `select 1` and also reports the active `environment`, `DASHBOARD_MODE`
(`mode`) and whether uploads are served (`uploads`). An external monitor (UptimeRobot) pings
`https://g03-dashboard-api.vercel.app/health` every 5 minutes, which keeps the Neon compute
(which scales to zero after 5 minutes of inactivity on the Free plan) awake around the clock and
therefore spends the monthly compute allowance. The ping does **not** guarantee Vercel keeps the
function instance warm.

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

## Data classes

The backend only ever serves **PUBLIC_ACADEMIC** rows, enforced by the rule below. The three
classes (PUBLIC_ACADEMIC, PROJECT_INTERNAL, PARTNER_CONFIDENTIAL) and the per-artifact
classification live in
[§4.1.8 Privacy Policy](../../documents/documentation.md#418-privacy-policy); they are not
restated here so they cannot drift.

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
