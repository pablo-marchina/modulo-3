# Dashboard frontend

Web interface of the Care Potential Dashboard. It lets a non-technical user explore the estimated claims-based utilization of breast cancer care services in the North region of Brazil, by municipality, service, age and sex, together with the model behind the estimates.

The app reads the deployed dashboard API. When no API address is configured, it runs on a synthetic data source that follows the same contract, and every page says so.

**Live dashboard: https://g03-dashboard.vercel.app.** It opens in any browser, on a computer or a phone, and requires a login; accounts are created by the backend team (see Authentication). Share this address only: the per-deployment addresses Vercel prints (`g03-dashboard-<id>-inteli4.vercel.app`) are behind Vercel's deployment protection and ask for a Vercel login.

The two-minute walk through the live dashboard for the pitch, with what to click and say, is in [`dashboard/DEMO.md`](../DEMO.md). Screenshots of every view, taken from the live site, are in [`assets/dashboard/screenshots/`](../../assets/dashboard/screenshots/).

## Stack

- **Next.js** (App Router) with **React** and **TypeScript**. Next.js deploys natively on Vercel, where the dashboard is hosted. The app is client-rendered: all data comes from the FastAPI backend in `dashboard/backend/`, and the app defines no API routes of its own. A rewrite in `next.config.ts` forwards the site's `/api` path to that backend.
- **Tailwind CSS** for styling.
- **TanStack Query** for data fetching, caching and the loading and error states of every view.
- **Recharts** for charts. It is built on React components and SVG, so charts are composed like the rest of the interface and stay responsive without extra setup.

## Running locally

Requires Node.js 20.9 or later and npm.

```bash
cd dashboard/frontend
cp .env.example .env.local
npm install
npm run dev
```

Then open http://localhost:3000. Without `.env.local`, the app runs on the synthetic data.

| Command | What it does |
|---|---|
| `npm run dev` | Development server with hot reload |
| `npm run build` | Production build, including the type check |
| `npm run start` | Serves the production build |
| `npm run lint` | ESLint |

## Configuration

| Variable | Value | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `https://g03-dashboard-api.vercel.app` | Base URL of the dashboard API, the target of the `/api` rewrite. Unset, the app uses the synthetic data source. |

The value is read at build time and ends up in the browser bundle, so it must never hold a secret. Changing it requires a new build (on Vercel, a redeploy). The upload API key is not configuration: an admin uploads with the session cookie, and the key is only an alternative for scripts, typed in the Add new data form.

## Deploying to Vercel

The site is the Vercel project `g03-dashboard` in the `inteli4` team. It is deployed with the Vercel CLI, because Vercel's Git import does not reach this repository's self-hosted GitLab. Pushing or merging does not update the live site: after a frontend change is merged, redeploy it.

**Updating the live site** (from an up-to-date checkout of the branch to publish):

```bash
cd dashboard/frontend
npx vercel login
npx vercel --prod
```

`npx vercel login` is needed once per computer, with an account in the `inteli4` team. On a computer that has not deployed before, `npx vercel --prod` first asks which project to use: pick the existing `g03-dashboard`, never a new one. The command deploys the files in the local folder, so check out the right branch first. When it finishes, open https://g03-dashboard.vercel.app and check that the Overview totals load and the synthetic data notice is absent.

**Setting up the project from scratch** (already done; only for a new project or team):

1. From `dashboard/frontend`, run `npx vercel login`, then `npx vercel` and create a new project. Keep the detected Next.js settings and the code directory `./`.
2. Add the API address for production: `npx vercel env add NEXT_PUBLIC_API_BASE_URL production`, with the value above.
3. Run `npx vercel --prod`. The first deployment, made before the variable existed, runs on the synthetic data; this one reads the API.

The API needs no change for a new deployment address, because the browser reaches it through the site's own `/api` path (see Data layer).

## Views

| Route | View | Main data |
|---|---|---|
| `/overview` | Overview: summary tiles, expected events by service and by state, observed and predicted rate by age, how to read the values | `/meta`, `/potential` |
| `/municipalities` | One municipality: observed and predicted rate by service, and every service, age and sex cell, with CSV export | `/rankings` (municipality list), `/potential` |
| `/rankings` | Municipalities or states by expected events, with level, size and Pareto-only controls, the Pareto column and CSV export, and a chart of observed rate against beneficiaries with the Pareto set highlighted | `/rankings` |
| `/segments` | Municipalities grouped into segments, filtered by state; says so when the server holds no segments for the period | `/segments`, `/rankings` (names) |
| `/plans` | Potential by operator and plan within a municipality: treatment basket, operator and plan filters, basket totals, the tri-state gate and the coverage report | `/plans`, `/plans/filters` |
| `/model` | The selected model with its development and sealed holdout results, the model comparison, the out-of-time test that chose it, its error by service, what the dispersion range means, the limitations, and how claims become potential | `/model`, frozen results in `fixtures/` |
| `/add-data` | Upload of a new reference month, with every validation error listed and the new period added to the selector; on a server with uploads turned off, a notice and a disabled form | `/meta`, `/health`, `POST /datasets` |

## Structure

```
src/
  app/                  routes, root layout and providers
  components/
    evidence/           evidence badge, value with badge, legend
    filters/            shared filter bar and its state
    layout/             app shell, Pathways logo, page header, section, unavailable notice
    views/              one component per view
    query-state.tsx     loading and error states of a query
    stat-tile.tsx       summary tile with loading and empty states
    export-button.tsx   CSV export of the table on screen
    municipality-picker.tsx  municipality selector shared by the detail views
  lib/
    domain.ts           data domain and evidence types
    overview.ts         overview summary and distribution calculations
    municipality.ts     per-service rates and cell ordering for one municipality
    visibility.ts       which values the "Values shown" filter lets through
    colors.ts           chart and logo colors, mirroring the theme tokens
    csv.ts              CSV writer
    download.ts         browser file download
    api/
      types.ts          response shapes of the dashboard API
      measures.ts       values paired with their evidence type
      source.ts         data source interface and the choice of source
      http.ts           data source that reads the dashboard API
      mock.ts           synthetic data source
      export.ts         CSV export file built from table rows
      hooks.ts          TanStack Query hooks
      fixtures/         model cards from the backend snapshot, and the frozen out-of-time and per-service results
```

## Authentication

The dashboard requires a login. `src/proxy.ts` (Next 16's renamed middleware) redirects any visitor without a session cookie to `/login`, and that page posts the email and password to `/api/auth/login` (through the `/api` rewrite), which sets the httpOnly session cookie. Because the cookie is httpOnly, the browser cannot read it: `src/lib/auth.tsx` calls `/api/auth/me` to learn who is signed in, and offers the logout button in the sidebar. When any data request answers **401** (an expired or revoked session) the data layer sends the browser back to `/login?next=…`, and after signing in the browser returns to that page.

Accounts are created by the backend team with `dashboard-create-user`; there is no signup. A `viewer` sees every view except "Add new data"; an `admin` sees it too. In the synthetic build (no `NEXT_PUBLIC_API_BASE_URL`) there is no backend, so the proxy lets every page through and no login is required.

## Data layer

Views never call `fetch` directly. They use the hooks in `src/lib/api/hooks.ts`, which read from the data source in `src/lib/api/source.ts`. With `NEXT_PUBLIC_API_BASE_URL` set, that is the HTTP source in `http.ts`; without it, the synthetic source in `mock.ts`. Both implement the same interface, so the views do not know which one is in use.

The HTTP source calls the site's own `/api` path, which `next.config.ts` rewrites to the API. The browser therefore only talks to the site it loaded: the API does not need to list the site's address among its allowed origins, so a new deployment or preview URL works without a backend change, and every response header is readable.

- Failed requests become errors with a message a user can read: the status and the server's `detail`, a timeout (30 seconds for reads, 2 minutes for uploads), or an unreachable server. Every view shows them with a retry button. A view whose queries wait for `/meta` shows the `/meta` error instead of loading forever.

- `src/lib/api/types.ts` mirrors the response schemas of `dashboard/API.md` field by field.
- `src/lib/api/measures.ts` pairs each value with its evidence type for display, using the `observed_evidence_type` and `predicted_evidence_type` the backend sends with each row.
- `useResolvedFilters` resolves the reference period: the period selected in the filter bar, or the current period from `/meta` when none is selected. Queries wait for it, so a view never mixes several months.
- The "Values shown" filter only decides which values a view displays. `rowFilters` keeps it out of the `/potential` request and its cache key, so changing it never refetches the same rows.
- `/plans` always answers 200. Its envelope carries the tri-state gate (`PASS`, `WARN`, `BLOCK`) with the reason, the counted services, the operator and plan scope, the coverage report and the basket totals. The gate grades how much of the selection rests on thin census strata (fewer than 30 members): `PASS` while thin strata hold at most 5% of the served beneficiaries, `WARN` above that, and `BLOCK` when nothing can be served. With `BLOCK` it has no rows and the view shows the reason; with `WARN` it shows the warning and the rows. The thresholds are mirrored in `src/lib/domain.ts` (`MIN_CENSUS_SUPPORT`, `THIN_SHARE_MAX_PCT`) from the backend's `app/domain.py`. The operator and plan codes come from `/plans/filters`, and a code the selected period does not have is never sent.
- `POST /datasets` errors (401, 403, 409 and 422 with the list of messages, and 503 when the server has uploads turned off, as on the public deployment) come back as an outcome rather than an exception, so the Add new data view can list each message as the server wrote it; a 401 also sends the browser back to the login page. A successful upload refreshes every cached query, so the new period appears in the selector without a page reload. An admin uploads with the session cookie; the API-key field in the form is only for scripts, and the app sends it with that request only and never stores it or ships it in the code. On a server that reports `"uploads": false` in `/health`, as the public site does, the view says so before the form and disables it, so nobody picks a file and types a key only to be refused.
- The municipality picked in the Municipalities view is kept apart from the shared filters, so a closer look at one place never narrows the Overview totals or the rankings. When none is picked, or the picked one is outside the selected state, the view opens on the municipality with the most expected events.

The synthetic data keeps the properties of the real modeling table: most cells have zero observed claims, every cell has a predicted rate, and the beneficiary exposure of a municipality, age and sex is repeated in each of its service rows. It has two reference months, and one municipality per state is marked with the `SEALED_HOLDOUT` prediction origin. June 2025 has no rows for Roraima at age Unknown, so the empty state can be reached. The release gate is open with the backend's current reason, since it is open today. As in the backend, the plan mix is loaded for July 2025 only, so June 2025 and any uploaded month show the plans layer as `BLOCK`. Synthetic municipality RR-3 is small, so its strata have thin census support and its plans layer shows `WARN`. An uploaded month is validated with a subset of the backend's rules and kept in memory until the page is reloaded; the synthetic source does not check the API key, so the 401 message only appears against the real server. Municipality codes and names are synthetic. The model cards in `src/lib/api/fixtures/model-cards.json` are a copy of the backend's bundled snapshot of the frozen model comparison.

## Table export

Municipalities and Rankings export the table on screen as CSV through `exportTable` in the data source. The request names the endpoint whose rows are exported (`potential` or `rankings`), the same filters the view used, and the columns to write, so the file has the same rows as the table. It has every column shown on screen plus the columns that make a row usable on its own: the period, the municipality code and name, the state, the observed claim count and the model version. Evidence types, shown on screen as badges, become their own columns.

The backend has no export endpoint yet, so both data sources build the file in the browser from the same rows (`export.ts`). The proposed endpoint is `GET /export?table=potential|rankings&<the endpoint's filters>&columns=<field names>`, answering `text/csv`; connecting it only changes the data source. The CSV writer prefixes text cells that start with `=`, `+`, `-` or `@`, so a spreadsheet never evaluates a cell as a formula, and the file starts with a byte order mark so accented names open correctly.

## Overview summary

The summary tiles are computed in `src/lib/overview.ts` from the cells that match the filters:

- **Beneficiary exposure** counts each municipality, age and sex once. Summing the service rows would count the same beneficiaries once per service.
- **Expected events** adds the predicted expected events of every cell. Without a service filter, the total is labeled service-event equivalents. It carries a badge for every evidence type behind it, so a selection that mixes model predictions with post-stratified values shows both.
- **Model version** lists the model versions recorded on the rows in the selection.
- **Plans by city layer** shows the plans gate from `/meta` (`gates.plans`): its status (`PASS`, `WARN` or `BLOCK`) and its reason. The server grades it for the current period only, so the caption names that period, and points to Plans by city when another period is selected.

A selection with no data shows an empty state instead of a zero. In the synthetic data, choose June 2025, Roraima and age Unknown to see it.

The three charts under the tiles come from the same cells, through `overviewDistributions`:

- **Expected events by service** and **by state** add the predicted expected events of each service or state.
- **Rate per 1,000 by age** shows the observed and the predicted rate of each age bucket, in the canonical order. Rates do not add, so each is the bucket's summed claims or expected events over its beneficiaries, with each municipality, age and sex counted once, as in the tiles. Without a service filter both rates cover every service, in service-event equivalents per 1,000; the sex filter decides which sexes they cover.

Each chart follows the "Values shown" filter, like the tiles.

The totals need the whole selection in one response. The HTTP source asks `/potential` for its maximum of 100,000 rows (the full North region table for one period has about 20,000) and refuses to show totals from a partial response: the view shows an error asking to narrow the filters. It compares the rows received with `X-Total-Count`; if that header is ever missing, a response that fills the limit is treated as partial.

## Model and method

The selected model, its development folds, its sealed holdout result and the model comparison come from `/model`. Error metrics carry the Observed badge, because they are measured by comparing predictions with observed rates on municipalities the model did not train on.

The out-of-time test that chose the model (August to December 2025, pre-registered, with the first run as the official result) and the rate table's error by service are not served by the dashboard API. Both are frozen records, so the view reads them from `src/lib/api/fixtures/final-model-evidence.json`, a trimmed copy of `assets/final_model/final_model_decision_art8.json` and `assets/final_model/metrics_by_service_202507.json` that records each source's path and SHA-256 (LF line endings). If either source changes, regenerate the copy from it rather than editing numbers by hand.

The private-plan coverage by state from the ANS Caderno de Informação is not in the repository or the API, so the view does not show it; the limitations say that only beneficiaries of private plans are covered.

## Design

The interface carries the Pathways identity and a palette aligned with the partner's corporate blue. Each color has a single meaning, so a reader learns it once:

| Color | Token | Used for |
|---|---|---|
| Blue `#0056A4` | `brand` | What the user can act on (menu, buttons, links, focus), section titles and markers, and the Predicted badge and bars |
| Green `#3E7A3A` | `accent` | The Observed badge and bars, quality checks that passed, and successful uploads |
| Violet | Tailwind `violet` | The Post-stratified badge |
| Fuchsia | Tailwind `fuchsia` | The Scenario badge |
| Navy `#0B2540` | `brand-900` | Page titles |
| Grey | Tailwind `slate` | Text, borders, and chart series with no evidence meaning (the sealed holdout, places outside the Pareto set) |
| Amber and red | Tailwind defaults | Warnings, thin support, blocked layers and errors, and nothing else |

The only exception is the Pathways logo, which keeps its own blue and green. The brand colors are theme tokens in `src/app/globals.css`; chart fills, chart strokes and the logo read the same values from `src/lib/colors.ts`, and `src/app/icon.svg` repeats them because a static icon cannot import code.

Numbers keep a fixed number of decimals within a column (`formatNumber`), so 35.20 lines up with 8.29, and chart axes and tooltips use thousands separators like the rest of the page. Tables that use the compact one-letter badges (O, P, PS, S) show a key under them, since a badge's `title` only appears on hover. On a phone the menu wraps onto several lines so every view stays visible, and on a wide screen the content stops at 80rem.

Page titles use the system serif stack and the rest of the text uses the system sans-serif stack, so production builds do not depend on downloading external font files. The logo in `src/components/layout/pathways-logo.tsx` and the browser tab icon in `src/app/icon.svg` redraw the group's logo as SVG, so they stay sharp at any size.

Hierarchy comes from size, spacing and type rather than heavy color blocks. Page and section titles use the display stack, with a hairline under the page header. Every card shares one `surface` utility (defined in `globals.css`: a hairline border and a soft shadow). Summary tiles come in two weights through `StatTile`'s `emphasis`: `primary` for the figures a reader comes for (set large) and `secondary` for context such as the period and the model version (set smaller), so the size of a number says how much it matters. The active menu item is a light blue tint with a thin left rule, not a solid block.

## Rules the interface follows

- **Every number carries its evidence type.** The data distinguishes `OBSERVED`, `OBSERVED_DERIVED`, `MODEL_PREDICTED`, `POST_STRATIFIED` and `SCENARIO_ALLOCATED`, shown as four badges: Observed, Predicted, Post-stratified and Scenario. A row can hold values of different types (an observed rate next to a predicted rate), so the badge belongs to each value, not to the row.
- **Figures are a claims-based utilization proxy.** They count service events, not people. A total across services is labeled service-event equivalents.
- **Age buckets keep their canonical order**: `<40`, `40-49`, `50-59`, `60-69`, `70+`, `Unknown`.
- **Gated layers explain themselves.** When a data layer does not pass its quality check, the view shows the check status and the reason instead of the data.
- **Nothing partner-confidential is displayed.** The app is public, so it only shows ANS-derived data and model outputs.
