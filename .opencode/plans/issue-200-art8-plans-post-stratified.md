# Issue #200 — ART-8 treatment basket, operator/plan filters, tri-state gate

Backend-only implementation of `GET /plans` over the post-stratified output.

## Decisions locked (with the user)

| Decision | Choice |
| --- | --- |
| Storage | New `plan_mix` table holding the census mix; expansion at query time |
| `plan_city` table | Physical table dropped; the **name** is repurposed at the API layer (`/plans`, `PlanCityOut`) for post-stratified rows |
| Gate | Per-request, evaluated over the filtered slice |
| Response | Envelope with `limit`/`offset` + total count |

## Research findings that shape the work

1. **Coverage is 100%.** V2 has 3,976 `(cd_municipio, sexo, age_bucket)` strata; all
   3,976 have census support, minimum support 1. The earlier "55 uncovered" figure was an
   artifact of comparing V2's 5 `age_bucket` values against the census's 13 raw
   `FAIXA_ETARIA` values without mapping. No fallback and no coverage block is needed.

   Mapping: `Menos de 1 ano, 1 a 4, 5 a 9, 10 a 14, 15 a 19, 20 a 29, 30 a 39` → `<40`;
   `40 a 49` → `40-49`; `50 a 59` → `50-59`; `60 a 69` → `60-69`;
   `70 a 79, 80 anos ou mais` → `70+`; `Nao identificado` → `Unknown`.

2. **The census is an exact uniform 1/5 subsample of V2.** The stratum exposure ratio is
   `5.0` for every one of the 3,976 strata (min = max = 5.0). The post-stratification is
   therefore proportionally exact: plan shares carry onto V2 exposure with no distortion.
   This is the core justification and belongs in the issue and the PR description.

3. **`Potential` is already the post-stratification base.** `models.py:65` sits at exactly
   `(period_id, cd_municipio, category, age_bucket, sexo)` with `exposure`, `claim_count`,
   `predicted_rate_per_1000`, `predicted_expected_events`, and is already populated by
   `load_neon.py` and by the #198 `ingest.py` path. Only the plan-mix side is missing.

4. **The loader already reads the census.** `load_neon.py:43` declares
   `DEFAULT_EXPOSURE = data/interim/beneficiary_exposure_north_202507.csv`, currently used
   only to resolve municipality names. Extending it is the natural home, which largely
   dissolves the issue's "census loading belongs to the loader issue" concern.

5. **`API.md:76` already promised this change**: "The sprint plan reshapes `plan_city` as
   potential by operator and plan, gated by `PASS`, `WARN` and `BLOCK`".

6. **The frontend already fixed the contract**, and it differs from the current backend
   (`frontend/src/lib/api/types.ts:91-106`): `PlanCityRow` at plan grain, and `PlansResponse`
   as a union returned with **HTTP 200 always**, not a bare list plus 409. `Meta.gates.plans`
   is nested, not the flat `MetaOut.gate`. `POST_STRATIFIED` already exists in both
   `app/domain.py:14` and the frontend `EVIDENCE_TYPES`. There is no HTTP data source yet
   (`api/source.ts:26` is still `mockSource`), so nothing on the frontend breaks.

## Scale

- V2 / `Potential`: 19,880 rows = 3,976 strata × 5 services.
- Census mix: 200,734 rows; 450 municipalities (V2) of 456 in the census, none missing;
  429 operators, 5,676 plans, 5 `MODALIDADE_OPERADORA`.
- Plan-grain expansion: **616,950** rows. Operator-grain: 199,150. Median 7 plans/stratum,
  p90 60, max 1,528.

## Support quality drives the gate

Restricted to V2's own strata, thin census support is material, not negligible:

| census support | strata | share of exposure |
| --- | --- | --- |
| `< 5` | 32.1% | 18.4% |
| `< 10` | 48.7% | 29.2% |
| `< 30` | 70.1% | 46.1% |
| `< 100` | 84.6% | 52.0% |

12.0% of `(stratum, plan)` pairs rest on a single census member. 481 pairs have exactly one.

The per-request gate is genuinely discriminating, which is why it was chosen over a global
gate. Share of exposure sitting in strata with support `< 30`, by municipality:

- 40 of 450 municipalities are 0% thin → `PASS`.
- 161 of 450 are 100% thin → `WARN`.
- Median 37.4%.
- The two largest centres are clean: Belém `130260` (3.37M) and Santarém `150140` (2.0M).
- By UF, median thin share: AM 100.0, RR 100.0, TO 63.9, AC 44.9, PA 27.2, RO 25.8, AP 23.9.

## Data model

### New table `plan_mix`

Grain: `(period_id, cd_municipio, sexo, age_bucket, cd_operadora, cd_plano)`.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | int PK | |
| `period_id` | FK `periods.id` | indexed |
| `cd_municipio` | `String(16)` | indexed |
| `sg_uf` | `String(2)` | denormalised so the UF filter avoids a join |
| `sexo` | `String(16)` | |
| `age_bucket` | `String(16)` | |
| `cd_operadora` | `String(32)` | indexed |
| `cd_plano` | `String(32)` | indexed |
| `modalidade` | `String(64)` | nullable, from `MODALIDADE_OPERADORA` |
| `beneficiarios` | int | census members in this stratum/plan |
| `share` | float | `beneficiarios / total do estrato`, computed at load time |

Unique constraint on the full grain. Indexes on `(period_id, cd_operadora, cd_plano)` for the
new filters and `(period_id, cd_municipio, sexo, age_bucket)` for the join.

`share` is materialised rather than computed with a window function at request time, keeping
the served path free of window scans.

### Dropped

`plan_city` (models.py:126) and its 6 synthetic fixture rows. The `tier`/`score`/`rank`/
`recommended_service`/`rationale` columns are synthetic prioritisation with no
post-stratification meaning and no consumer beyond the fixture and one test.

The name survives at the API layer: the `/plans` resource and `PlanCityOut` now carry
post-stratified rows, matching what `API.md:76` and the frontend `PlanCityRow` already mean.

## Post-stratification semantics

Join `Potential` to `plan_mix` on `(cd_municipio, sexo, age_bucket)` only. The mix is
service-independent, which is exactly why the expansion is 19,880 × plans rather than a
separate table per service.

Per output row:

- `exposure = Potential.exposure × share` — `POST_STRATIFIED`
- `predicted_expected_events = Potential.predicted_expected_events × share` — `POST_STRATIFIED`
- `predicted_rate_per_1000` passes through **unchanged**. The rate is per person and
  plan-independent, matching the frontend note "Plan behavior is not modeled: every plan
  shares the municipality rate for the same profile". Only the counts are split.
- `evidence_type = "POST_STRATIFIED"` on the row, mirroring how `/potential` carries
  `observed_evidence_type` / `predicted_evidence_type`.
- `support_n` and `support_level` added per row so the UI can badge thin rows and the `WARN`
  is actionable.

The served path must not import pandas or scikit-learn (`load_neon.py:12`). The expansion is
pure SQLAlchemy.

Cross-service sums are service-event equivalents, never patients, per
`domain.PROXY_NOTE` (domain.py:50).

## Gate

`GateStatus` (gates.py:14) becomes `status: "PASS" | "WARN" | "BLOCK"` plus `available` and
`reason`, using the already-declared `domain.GATE_STATUSES` (domain.py:34). `provisional`
goes away.

Evaluated per request over the filtered slice, after the ART-7 release gate:

- `BLOCK` — ART-7 release gate closed (existing conditions), or no `plan_mix` rows for the
  requested period, or the slice resolves to no strata.
- `WARN` — any served stratum has census support `< 30`. The reason carries the count of thin
  strata and their share of served exposure.
- `PASS` — every served stratum has support `>= 30`, and the release gate is open.

`/meta` → `gates.plans` carries the period-level status for the default slice, so the shell
can render the layer's availability without a second request.

`require_gate` (deps.py) keeps gating non-plans endpoints on the release gate alone. Only
`/plans` consults the post-stratification quality dimension, so `BLOCK` is handled as a
refusal rather than an exception for that route.

## API contract

### `GET /plans`

Always **200**. Replaces the current bare list plus 409.

```json
{
  "available": true,
  "gate": { "status": "WARN", "available": true,
            "reason": "2812 of 3976 served strata rest on fewer than 30 census members (46.1% of exposure)" },
  "total": 616950,
  "limit": 200,
  "offset": 0,
  "rows": [
    { "period_code": "202507", "cd_municipio": "130260", "sg_uf": "PA",
      "cd_operadora": "0001", "cd_plano": "0001-01", "category": "breast_imaging",
      "sexo": "Feminino", "age_bucket": "40-49",
      "exposure": 41230.5, "predicted_expected_events": 61.8,
      "evidence_type": "POST_STRATIFIED", "support_n": 940, "support_level": "ADEQUATE" }
  ]
}
```

When `BLOCK`, the same envelope with `"available": false` and no `rows` key — matching
`PlansResponse` (types.ts:104).

Query parameters, all optional:

| Parameter | Behaviour |
| --- | --- |
| `period` | as today |
| `cd_operadora` | repeatable, filter |
| `cd_plano` | repeatable, filter |
| `cd_municipio` | repeatable, filter |
| `uf`, `service`, `age`, `sex` | filter, matching `Filters` in types.ts:38 |
| `limit` / `offset` | pagination, server-side default `limit` |

`422` for an unknown `cd_operadora` or `cd_plano` for the requested period, per the
acceptance criteria. `400` stays reserved for malformed enums such as a bad `uf`.

`total` is the count of the filtered slice, so the UI can page.

### `GET /meta`

`gate: GateOut` becomes `gates: { plans: LayerGate }`, matching `Meta` (types.ts:33).
`operators` and `plans` lists are added so the frontend can populate the filter dropdowns
without hardcoding 429 operators and 5,676 plans.

### Breaking changes

Both are deliberate and must land in the same commit as the contract switch:

- `test_plans_served_when_gate_open` (test_api.py:192) asserts a bare list with `rank`.
- `test_plans_gated_when_evidence_missing` (test_api.py:175) asserts 409 plus `detail`.
- The `/meta` gate assertion at test_api.py:35 checks `body["gate"]["open"]`.

## Files

| File | Change |
| --- | --- |
| `app/models.py` | Add `PlanMix`; remove `PlanCity` |
| `app/schemas.py` | `PlanCityOut` → post-stratified shape; add `LayerGateOut`, `PlansOut`; `MetaOut.gate` → `gates.plans`; add `operators`/`plans` |
| `app/gates.py` | Tri-state `GateStatus`; post-stratification evaluation; `available` |
| `app/deps.py` | `require_gate` for the release gate; add the plans-slice gate dependency |
| `app/routers/plans.py` | Rewrite: filters, join, pagination, envelope |
| `app/routers/meta.py` | Nested `gates.plans`; `operators`/`plans` |
| `app/routers/potential.py` | Unchanged, but shares the support-level vocabulary |
| `app/main.py` | `GateClosedError` handling for the non-plans routes only |
| `app/domain.py` | `GATE_STATUSES` becomes live; add `MIN_CENSUS_SUPPORT = 30`, `SUPPORT_LEVELS`, `DEFAULT_PLANS_LIMIT` |
| `load_neon.py` | Load the census mix into `plan_mix`, reusing `DEFAULT_EXPOSURE`; add `rows_mix_from_frame` |
| `app/seed.py` | Replace the `plan_city` fixture block with a small post-stratified `plan_mix` fixture |
| `app/fixtures/synthetic_202507.json` | Synthetic `plan_mix` rows covering thin and adequate strata |
| `alembic/versions/<rev>_post_stratified_plan_mix.py` | New revision after `629b433faa20`: create `plan_mix`, drop `plan_city` |
| `tests/test_api.py` | Rewrite the two `/plans` tests; add filter, 422, pagination, envelope, gate-status tests |
| `tests/test_load_neon.py` | Add mix-loading tests, `assert_public_columns` on the mix |
| `API.md` | Rewrite the gate section (76-94) and `GET /plans` (214-216); fix line 72's "no operator identifier is exposed" |
| `app/confidentiality.py` | Unchanged — the census is public; `market_share_*` stays forbidden |

## Sequencing

1. **Branch** `feat(#200)/art8-plans-post-stratified` off `origin/develop` (`1b241cc`).
   `plan_city` is only ever populated by the fixture, so the drop is safe.
2. `domain.py` constants, then `models.py` + migration. Run `alembic check`.
3. `PlanMix` loader in `load_neon.py` + fixture + `seed.py`.
4. Tri-state `gates.py` and the `deps.py` split.
5. `/plans` rewrite and `/meta` reshape — the breaking commit.
6. Tests, then `API.md`.
7. Verify: `pixi run -e dashboard dashboard-test`, `pixi run -e dashboard-load dashboard-load dashboard-test`,
   `alembic check`, secret scan.

## Risks

- **Payload size.** 616,950 rows unfiltered. `limit` defaults server-side; `total` lets the UI
  page. Worth confirming the default is acceptable to the frontend.
- **Float exposure.** `exposure × share` is fractional. Keep `exposure` a float in the
  response; the census is a 1/5 sample so these are estimates, which is what
  `POST_STRATIFIED` communicates.
- **SQLite in tests.** The join and pagination must work on SQLite as well as Postgres, so
  no Postgres-only SQL.
- **Neon.** Still unprovisioned. Validation is SQLite plus loader tests; the MR must state
  that, as #198's did.
- **`in`-filter on 5,676 plans.** Cap the number of repeatable values accepted.
