# Dashboard frontend

Web interface of the Care Potential Dashboard. It lets a non-technical user explore the estimated claims-based utilization of breast cancer care services in the North region of Brazil, by municipality, service, age and sex, together with the model behind the estimates.

The app currently runs on a synthetic data source that follows the dashboard API contract and covers the full data domain. Every view works against it, so connecting the deployed backend only needs an HTTP implementation of the data source.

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
| `/municipalities` | One municipality: observed and predicted rate by service, and every service, age and sex cell, with CSV export | `/rankings` (municipality list), `/potential` |
| `/rankings` | Municipalities or states by expected events, with level, size and Pareto-only controls, the Pareto column and CSV export | `/rankings` |
| `/segments` | Municipalities grouped into segments, filtered by state | `/segments`, `/rankings` (names) |
| `/plans` | Potential by operator and plan within a municipality: treatment basket, operator and plan filters, basket totals, the tri-state gate and the coverage report | `/plans`, `/plans/filters` |
| `/model` | The selected model with its development and sealed holdout results, the model comparison, what the dispersion range means, the limitations, and how claims become potential | `/model` |
| `/add-data` | Upload of a new reference month, with every validation error listed and the new period added to the selector | `/meta`, `POST /datasets` |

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
    export-button.tsx   CSV export of the table on screen
    pending-block.tsx   a block whose data the API does not serve yet
    municipality-picker.tsx  municipality selector shared by the detail views
  lib/
    domain.ts           data domain and evidence types
    overview.ts         overview summary calculation
    municipality.ts     per-service rates and cell ordering for one municipality
    visibility.ts       which values the "Values shown" filter lets through
    csv.ts              CSV writer
    download.ts         browser file download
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
- `/plans` always answers 200. Its envelope carries the tri-state gate (`PASS`, `WARN`, `BLOCK`) with the reason, the counted services, the operator and plan scope, the coverage report and the basket totals. With `BLOCK` it has no rows and the view shows the reason; with `WARN` it shows the warning and the rows. The operator and plan codes come from `/plans/filters`, and a code the selected period does not have is never sent.
- `POST /datasets` errors (401, 409 and 422 with the list of messages) come back as an outcome rather than an exception, so the Add new data view can list each message as the server wrote it. A successful upload refreshes every cached query, so the new period appears in the selector without a page reload. The upload needs the server's API key, which the person uploading types in the form; the app sends it with that request only and never stores it or ships it in the code.
- The municipality picked in the Municipalities view is kept apart from the shared filters, so a closer look at one place never narrows the Overview totals or the rankings. When none is picked, or the picked one is outside the selected state, the view opens on the municipality with the most expected events.

The synthetic data keeps the properties of the real modeling table: most cells have zero observed claims, every cell has a predicted rate, and the beneficiary exposure of a municipality, age and sex is repeated in each of its service rows. It has two reference months, and one municipality per state is marked with the `SEALED_HOLDOUT` prediction origin. June 2025 has no rows for Roraima at age Unknown, so the empty state can be reached. The release gate is open with the backend's current reason, since it is open today. As in the backend, the plan mix is loaded for July 2025 only, so June 2025 and any uploaded month show the plans layer as `BLOCK`. Synthetic municipality RR-3 is small, so its strata have thin census support and its plans layer shows `WARN`. An uploaded month is validated with a subset of the backend's rules and kept in memory until the page is reloaded; the synthetic source does not check the API key, so the 401 message only appears against the real server. Municipality codes and names are synthetic. The model cards in `src/lib/api/fixtures/model-cards.json` are a copy of the backend's bundled snapshot of the frozen model comparison.

## Table export

Municipalities and Rankings export the table on screen as CSV through `exportTable` in the data source. The request names the endpoint whose rows are exported (`potential` or `rankings`), the same filters the view used, and the columns to write, so the file has the same rows as the table. It has every column shown on screen plus the columns that make a row usable on its own: the period, the municipality code and name, the state, the observed claim count and the model version. Evidence types, shown on screen as badges, become their own columns.

The backend has no export endpoint yet, so the synthetic source builds the file in the browser from the same rows. The proposed endpoint is `GET /export?table=potential|rankings&<the endpoint's filters>&columns=<field names>`, answering `text/csv`; connecting it only changes the data source. The CSV writer prefixes text cells that start with `=`, `+`, `-` or `@`, so a spreadsheet never evaluates a cell as a formula, and the file starts with a byte order mark so accented names open correctly.

## Overview summary

The summary tiles are computed in `src/lib/overview.ts` from the cells that match the filters:

- **Beneficiary exposure** counts each municipality, age and sex once. Summing the service rows would count the same beneficiaries once per service.
- **Expected events** adds the predicted expected events of every cell. Without a service filter, the total is labeled service-event equivalents. It carries a badge for every evidence type behind it, so a selection that mixes model predictions with post-stratified values shows both.
- **Model version** lists the model versions recorded on the rows in the selection.
- **Plans by city layer** shows the plans gate from `/meta` (`gates.plans`): its status (`PASS`, `WARN` or `BLOCK`) and its reason. The server grades it for the current period only, so the caption names that period, and points to Plans by city when another period is selected.

A selection with no data shows an empty state instead of a zero. In the synthetic data, choose June 2025, Roraima and age Unknown to see it.

The totals assume the whole selection arrives in one response. `/potential` returns at most `limit` rows (25,000 by default) and reports the full count in `X-Total-Count`. The HTTP data source must check that header, or the overview must move to an aggregated endpoint, before a selection can exceed that limit.

## Model and method

The selected model, its development folds, its sealed holdout result and the model comparison come from `/model`. Error metrics carry the Observed badge, because they are measured by comparing predictions with observed rates on municipalities the model did not train on.

The out-of-time result, the metrics by service and the private-plan coverage by state from the ANS Caderno de Informação are not served by the dashboard API yet. Their blocks say so instead of showing numbers, and they need only a data source call once the backend serves them.

## Rules the interface follows

- **Every number carries its evidence type.** The data distinguishes `OBSERVED`, `OBSERVED_DERIVED`, `MODEL_PREDICTED`, `POST_STRATIFIED` and `SCENARIO_ALLOCATED`, shown as four badges: Observed, Predicted, Post-stratified and Scenario. A row can hold values of different types (an observed rate next to a predicted rate), so the badge belongs to each value, not to the row.
- **Figures are a claims-based utilization proxy.** They count service events, not people. A total across services is labeled service-event equivalents.
- **Age buckets keep their canonical order**: `<40`, `40-49`, `50-59`, `60-69`, `70+`, `Unknown`.
- **Gated layers explain themselves.** When a data layer does not pass its quality check, the view shows the check status and the reason instead of the data.
- **Nothing partner-confidential is displayed.** The app is public, so it only shows ANS-derived data and model outputs.
