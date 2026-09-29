# Dashboard backend (ART-8, #185)

FastAPI service that serves the ART-8 dashboard. The contract lives in `dashboard/API.md`.

## Environment

The backend runs in its own pixi environment, so the notebook environment is untouched:

```bash
pixi install -e dashboard
```

Dependencies: FastAPI, uvicorn, pydantic, pydantic-settings, SQLAlchemy, psycopg, Alembic,
pytest and httpx. Defined in `pixi.toml` under `[feature.dashboard]`.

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
pixi run -e dashboard dashboard-bundle-art7    # refresh the committed ART-7 snapshot
pixi run -e dashboard-load dashboard-load-neon # load the real July development rows
```

Two environments split the dependencies. `dashboard` is minimal — FastAPI, uvicorn, pydantic,
SQLAlchemy, psycopg, Alembic, pytest — so a deployed serverless function stays light, and it
excludes the notebook stack via `no-default-feature`. `dashboard-load` is the superset that adds
`pandas`/`scikit-learn` for the one-off loader. `load_neon.py` imports those lazily, and a test
asserts no module under `app/` imports them, so the served request path stays light.

The real `potential` table is loaded from the canonical July 2025 V2 table, keeping development
rows only; `sealed_holdout` rows never reach Neon. Cross-service aggregates are labeled
`service_event_equivalents`, never "patients".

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
  art7.py             resolves the live vs bundled ART-7 inputs
  models.py           periods, model_card, potential, segments, plan_city
  schemas.py          response and request models
  deps.py             session dependency, API-key and gate dependencies
  gates.py            release/holdout gate
  confidentiality.py  PARTNER_CONFIDENTIAL guard
  seed.py             loads real model cards + synthetic fixture
  routers/            meta, potential, rankings, plans, segments, model, datasets
  fixtures/           synthetic_202507.json (+ builder)
  data/               committed ART-7 snapshot (gate + model cards)
load_neon.py          one-off loader of the July development rows into Neon
alembic/              migrations
scripts/              bundle_art7_inputs.py
tests/                pytest suite, one test per acceptance criterion
```

## PARTNER_CONFIDENTIAL rule

Nothing derived from the partner's market-share export may ever be loaded into Neon. The guard
in `app/confidentiality.py` refuses the columns `MARKET_SHARE_PCT`, `MARKET_SHARE_PCT_INT`,
`CD_CNES`, `NM_ESTABELECIMENTO_SAUDE`, and any source path under `data/raw/partner/`,
`data/interim/market_share_*` or `data/interim/market_structure_*`. `POST /datasets` also
rejects `source = "partner"`. This is covered by tests and documented in `dashboard/API.md`.
