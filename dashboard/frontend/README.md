# Dashboard frontend

Web interface of the Care Potential Dashboard. It lets a non-technical user explore the estimated claims-based utilization of breast cancer care services in the North region of Brazil, by municipality, service, age and sex, together with the model behind the estimates.

The app currently runs on a synthetic data source that covers the full data domain. The views are wireframes: they show where each filter, tile, chart and table will sit and which endpoint of the dashboard API feeds it.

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
  lib/
    domain.ts           data domain and evidence types
    api/
      types.ts          data shapes used by the views
      source.ts         data source interface used by every view
      mock.ts           synthetic data source
      hooks.ts          TanStack Query hooks
```

## Data layer

Views never call `fetch` directly. They use the hooks in `src/lib/api/hooks.ts`, which read from the data source in `src/lib/api/source.ts`. The current source is the synthetic one in `mock.ts`. Connecting the frontend to the dashboard API means adding an HTTP implementation of the same interface; the views do not change.

The synthetic data keeps the properties of the real modeling table: most cells have zero observed claims, the model always predicts a positive rate, and beneficiary exposure depends on municipality, age and sex but not on the service. Municipality codes and names are synthetic. The model comparison figures are the frozen results of the model comparison in `assets/model_comparison/results/`.

## Rules the interface follows

- **Every number carries its evidence type.** The data distinguishes `OBSERVED`, `OBSERVED_DERIVED`, `MODEL_PREDICTED`, `POST_STRATIFIED` and `SCENARIO_ALLOCATED`, shown as four badges: Observed, Predicted, Post-stratified and Scenario. A row can hold values of different types (an observed rate next to a predicted rate), so the badge belongs to each value, not to the row.
- **Figures are a claims-based utilization proxy.** They count service events, not people. A total across services is labeled service-event equivalents.
- **Age buckets keep their canonical order**: `<40`, `40-49`, `50-59`, `60-69`, `70+`, `Unknown`.
- **Gated layers explain themselves.** When a data layer does not pass its quality check, the view shows the check status and the reason instead of the data.
- **Nothing partner-confidential is displayed.** The app is public, so it only shows ANS-derived data and model outputs.
