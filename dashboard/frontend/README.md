# Dashboard frontend

Web interface of the Care Potential Dashboard. It lets a non-technical user explore the estimated claims-based utilization of breast cancer care services in the North region of Brazil, by municipality, service, age and sex, together with the model behind the estimates.

The app currently runs on a synthetic data source that follows the dashboard API contract and covers the full data domain. The Overview is a working view: its summary tiles respond to every filter. The other views are still wireframes that show where each filter, tile, chart and table will sit and which endpoint of the dashboard API feeds it.

## Stack

- **Next.js** (App Router) with **React** and **TypeScript**. Next.js deploys natively on Vercel, where the dashboard is hosted. The app is client-rendered: all data comes from the FastAPI backend in `dashboard/backend/`, and the app defines no API routes of its own.
- **Tailwind CSS** for styling.
- **TanStack Query** for data fetching, caching and the loading and error states of every view.
- **Recharts** for charts. It is built on React components and SVG, so charts are composed like the rest of the interface and stay responsive without extra setup.

## Running locally

Requires Node.js 20.9 or later and npm.

```bash
cd dashboard/frontend
npm install
npm run dev
```

Then open http://localhost:3000.

| Command | What it does |
|---|---|
| `npm run dev` | Development server with hot reload |
| `npm run build` | Production build, including the type check |
| `npm run start` | Serves the production build |
| `npm run lint` | ESLint |

## Views

| Route | View | Main data |
|---|---|---|
| `/overview` | Overview: summary tiles, distribution charts, how to read the values | `/meta`, `/potential`, `/rankings` |
| `/municipalities` | Observed and predicted values for one municipality | `/potential` |
| `/rankings` | Municipalities and states by expected events, with the Pareto set | `/rankings` |
| `/plans` | Potential by operator and plan within a municipality | `/plans` |
| `/model` | Model comparison, method and evidence types | `/model` |
| `/add-data` | Upload and validation of a new reference month | `/meta`, `POST /datasets` |

## Structure

```
src/
  app/                  routes, root layout and providers
  components/
    evidence/           evidence badge, value with badge, legend
    filters/            shared filter bar and its state
    layout/             app shell, page header, wireframe blocks, unavailable notice
    views/              one component per view
    query-state.tsx     loading and error states of a query
    stat-tile.tsx       summary tile with loading and empty states
  lib/
    domain.ts           data domain and evidence types
    overview.ts         overview summary calculation
    api/
      types.ts          response shapes of the dashboard API
      measures.ts       values paired with their evidence type
      source.ts         data source interface used by every view
      mock.ts           synthetic data source
      hooks.ts          TanStack Query hooks
      fixtures/         model cards copied from the backend snapshot
```

## Data layer

Views never call `fetch` directly. They use the hooks in `src/lib/api/hooks.ts`, which read from the data source in `src/lib/api/source.ts`. The current source is the synthetic one in `mock.ts`. Connecting the frontend to the dashboard API means adding an HTTP implementation of the same interface; the views do not change.

- `src/lib/api/types.ts` mirrors the response schemas of `dashboard/API.md` field by field.
- `src/lib/api/measures.ts` pairs each value with its evidence type for display, using the `observed_evidence_type` and `predicted_evidence_type` the backend sends with each row.
- `useResolvedFilters` resolves the reference period: the period selected in the filter bar, or the current period from `/meta` when none is selected. Queries wait for it, so a view never mixes several months.
- The "Values shown" filter only decides which values a view displays. `rowFilters` keeps it out of the `/potential` request and its cache key, so changing it never refetches the same rows.
- When the plans layer is closed, the backend answers `/plans` with 409 and the gate. The data source turns that into `{ available: false, gate }`, which the view shows as a notice.

The synthetic data keeps the properties of the real modeling table: most cells have zero observed claims, every cell has a predicted rate, and the beneficiary exposure of a municipality, age and sex is repeated in each of its service rows. It has two reference months, and one municipality per state is marked with the `SEALED_HOLDOUT` prediction origin. June 2025 has no rows for Roraima at age Unknown, so the empty state can be reached. The gate is open with the backend's current reason, since the release gate is open today. Municipality codes and names are synthetic. The model cards in `src/lib/api/fixtures/model-cards.json` are a copy of the backend's bundled snapshot of the frozen model comparison.

## Overview summary

The summary tiles are computed in `src/lib/overview.ts` from the cells that match the filters:

- **Beneficiary exposure** counts each municipality, age and sex once. Summing the service rows would count the same beneficiaries once per service.
- **Expected events** adds the predicted expected events of every cell. Without a service filter, the total is labeled service-event equivalents. It carries a badge for every evidence type behind it, so a selection that mixes model predictions with post-stratified values shows both.
- **Model version** lists the model versions recorded on the rows in the selection.
- **Plans by city layer** shows the gate from `/meta`, its reason, and whether the check behind it is provisional.

A selection with no data shows an empty state instead of a zero. In the synthetic data, choose June 2025, Roraima and age Unknown to see it.

The totals assume the whole selection arrives in one response. `/potential` returns at most `limit` rows (25,000 by default) and reports the full count in `X-Total-Count`. The HTTP data source must check that header, or the overview must move to an aggregated endpoint, before a selection can exceed that limit.

## Rules the interface follows

- **Every number carries its evidence type.** The data distinguishes `OBSERVED`, `OBSERVED_DERIVED`, `MODEL_PREDICTED`, `POST_STRATIFIED` and `SCENARIO_ALLOCATED`, shown as four badges: Observed, Predicted, Post-stratified and Scenario. A row can hold values of different types (an observed rate next to a predicted rate), so the badge belongs to each value, not to the row.
- **Figures are a claims-based utilization proxy.** They count service events, not people. A total across services is labeled service-event equivalents.
- **Age buckets keep their canonical order**: `<40`, `40-49`, `50-59`, `60-69`, `70+`, `Unknown`.
- **Gated layers explain themselves.** When a data layer does not pass its quality check, the view shows the check status and the reason instead of the data.
- **Nothing partner-confidential is displayed.** The app is public, so it only shows ANS-derived data and model outputs.
