"use client";

import { useState } from "react";
import { FilterBar } from "@/components/filters/filter-bar";
import { useFilters } from "@/components/filters/filters-context";
import { BadgeKey, EvidenceBadge, MeasureValue } from "@/components/evidence/evidence-badge";
import { PageHeader, Section, UnavailableNotice } from "@/components/layout/wireframe";
import { MunicipalityPicker, resolveMunicipality } from "@/components/municipality-picker";
import { QueryState } from "@/components/query-state";
import { StatTile, TileEmpty } from "@/components/stat-tile";
import { useMunicipalityOptions, usePlanFilters, usePlans, useResolvedFilters } from "@/lib/api/hooks";
import type { Measure, PlanCityRow, PlansParams, PlansResponse } from "@/lib/api/types";
import {
  CROSS_SERVICE_UNIT,
  MIN_CENSUS_SUPPORT,
  SERVICES,
  THIN_SHARE_MAX_PCT,
  sentence,
  serviceLabel,
  sexLabel,
} from "@/lib/domain";

const PAGE_SIZE = 50;

function postStratified(value: number): Measure {
  return { value, evidence_type: "POST_STRATIFIED" };
}

function Basket({ selected, onChange }: { selected: string[]; onChange: (services: string[]) => void }) {
  const toggle = (service: string) =>
    onChange(selected.includes(service) ? selected.filter((item) => item !== service) : [...selected, service]);
  return (
    <fieldset className="flex min-w-0 flex-col gap-2">
      <legend className="text-xs font-medium text-slate-600">Services that count</legend>
      <div className="flex flex-wrap gap-x-4 gap-y-2">
        {SERVICES.map((service) => (
          <label key={service} className="flex items-center gap-2 text-sm text-slate-800">
            <input
              type="checkbox"
              checked={selected.includes(service)}
              onChange={() => toggle(service)}
              className="h-4 w-4 rounded border-slate-300 accent-brand-700 focus:ring-brand-600"
            />
            {serviceLabel(service)}
          </label>
        ))}
      </div>
      <p className="text-xs text-slate-500">With no service ticked, every service counts.</p>
    </fieldset>
  );
}

function GateMessage({ response }: { response: PlansResponse }) {
  const { gate } = response;
  if (gate.status === "BLOCK") {
    return <UnavailableNotice title="This layer is not available for this selection." status="BLOCK" reason={gate.reason} />;
  }
  if (gate.status === "WARN") {
    return (
      <div role="status" className="flex flex-col gap-1 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950">
        <p className="text-sm font-semibold">
          More than {THIN_SHARE_MAX_PCT}% of this selection&apos;s beneficiaries sit in thinly supported strata{" "}
          <span className="font-normal text-amber-800">(gate status: WARN)</span>
        </p>
        <p className="text-sm">{sentence(gate.reason)}. The figures are shown, but rows marked Thin rest on few census members.</p>
      </div>
    );
  }
  return (
    <p role="status" className="rounded-lg border border-accent-200 bg-accent-50 p-3 text-sm text-accent-900">
      <span className="font-semibold">
        Thinly supported strata hold at most {THIN_SHARE_MAX_PCT}% of this selection&apos;s beneficiaries (gate status:
        PASS).
      </span>{" "}
      {sentence(gate.reason)}.
    </p>
  );
}

function Totals({ response }: { response: PlansResponse }) {
  const services = response.counted_services;
  const unit = services.length === 1 ? "expected events" : CROSS_SERVICE_UNIT;
  const scope = (value: string, kind: string) => (value === "SELECTED" ? `selected ${kind}` : `all ${kind}s`);
  // Over every operator and plan the plan shares add up to one, so the totals are the municipality's
  // own figures: the observed beneficiary count and the model's expected events. Only a selection of
  // operators or plans turns them into post-stratified allocations.
  const aggregate = response.operator_scope === "AGGREGATE" && response.plan_scope === "AGGREGATE";
  const exposure: Measure = {
    value: response.totals.exposure,
    evidence_type: aggregate ? "OBSERVED" : "POST_STRATIFIED",
  };
  const events: Measure = {
    value: response.totals.predicted_expected_events,
    evidence_type: aggregate ? "MODEL_PREDICTED" : "POST_STRATIFIED",
  };
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <StatTile label="Beneficiaries" caption="Counted once per municipality, age and sex, whatever the basket.">
          <span className="text-2xl font-semibold">
            <MeasureValue measure={exposure} digits={0} />
          </span>
        </StatTile>
        <StatTile
          label="Expected events"
          caption={services.length === 1 ? `Predicted ${serviceLabel(services[0]).toLowerCase()} events.` : `Summed over the basket, in ${CROSS_SERVICE_UNIT}. Events are not distinct people.`}
        >
          <span className="text-2xl font-semibold">
            <MeasureValue measure={events} digits={1} unit={unit} />
          </span>
        </StatTile>
      </div>
      <p className="text-sm text-slate-600">
        <span className="font-medium text-slate-700">Basket:</span> {services.map(serviceLabel).join(", ")} ·{" "}
        {scope(response.operator_scope, "operator")} · {scope(response.plan_scope, "plan")}.
      </p>
    </div>
  );
}

function Coverage({ response }: { response: PlansResponse }) {
  const { coverage } = response;
  if (coverage.uncovered_strata === 0) {
    return <p className="text-xs text-slate-500">Every modeled stratum in this selection is covered by the beneficiary census.</p>;
  }
  return (
    <p className="flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
      Strata the census does not cover are left out (rule: {coverage.rule}):
      <MeasureValue measure={{ value: coverage.uncovered_strata, evidence_type: "OBSERVED_DERIVED" }} digits={0} /> of
      <MeasureValue measure={{ value: coverage.modelled_strata, evidence_type: "OBSERVED_DERIVED" }} digits={0} /> strata,
      removing
      <MeasureValue measure={{ value: coverage.dropped_rows, evidence_type: "OBSERVED_DERIVED" }} digits={0} /> cells.
    </p>
  );
}

function PlanTable({ rows }: { rows: PlanCityRow[] }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="relative overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full min-w-[860px] text-left text-sm">
          <caption className="sr-only">Post-stratified potential by operator and plan</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Operator</th>
              <th scope="col" className="px-3 py-2 font-medium">Plan</th>
              <th scope="col" className="px-3 py-2 font-medium">Modality</th>
              <th scope="col" className="px-3 py-2 font-medium">Service</th>
              <th scope="col" className="px-3 py-2 font-medium">Age</th>
              <th scope="col" className="px-3 py-2 font-medium">Sex</th>
              <th scope="col" className="px-3 py-2 font-medium">Beneficiaries</th>
              <th scope="col" className="px-3 py-2 font-medium">Expected events</th>
              <th scope="col" className="px-3 py-2 font-medium">Census support</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row) => (
              <tr key={`${row.cd_operadora}-${row.cd_plano}-${row.category}-${row.age_bucket}-${row.sexo}`}>
                <td className="px-3 py-2 font-mono text-xs">{row.cd_operadora}</td>
                <td className="px-3 py-2 font-mono text-xs">{row.cd_plano}</td>
                <td className="px-3 py-2">{row.modalidade ?? "Not recorded"}</td>
                <td className="px-3 py-2">{serviceLabel(row.category)}</td>
                <td className="px-3 py-2">{row.age_bucket}</td>
                <td className="px-3 py-2">{sexLabel(row.sexo)}</td>
                <td className="px-3 py-2">
                  <MeasureValue measure={postStratified(row.exposure)} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue measure={{ value: row.predicted_expected_events, evidence_type: row.predicted_evidence_type }} digits={3} compact />
                </td>
                <td className="px-3 py-2">
                  <span className={row.support_level === "THIN" ? "font-medium text-amber-800" : "text-slate-700"}>
                    {row.support_level === "THIN" ? "Thin" : "Adequate"}
                  </span>{" "}
                  <MeasureValue measure={{ value: row.support_n, evidence_type: "OBSERVED" }} digits={0} compact />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <BadgeKey types={["POST_STRATIFIED", "OBSERVED"]} />
    </div>
  );
}

function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (page: number) => void }) {
  if (pages <= 1) return null;
  const button =
    "rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50";
  return (
    <div className="flex items-center gap-3 text-sm text-slate-600">
      <button type="button" className={button} disabled={page === 0} onClick={() => onPage(page - 1)}>
        Previous
      </button>
      <span>
        Page {page + 1} of {pages}
      </span>
      <button type="button" className={button} disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>
        Next
      </button>
    </div>
  );
}

export function PlansView() {
  const { filters: selected, focusMunicipality, setFocusMunicipality } = useFilters();
  const { filters, ready, meta } = useResolvedFilters(selected);
  const municipalities = useMunicipalityOptions(filters.period, filters.uf);
  const municipality = resolveMunicipality(municipalities.options, focusMunicipality);
  const planFilters = usePlanFilters(filters.period, ready);

  const [basket, setBasket] = useState<string[]>([]);
  const [operator, setOperator] = useState("");
  const [planInput, setPlanInput] = useState("");

  // An operator or plan only filters when the period actually has it, so changing the period never
  // sends a stale identifier the server would reject.
  const knownOperator = planFilters.data?.operators.includes(operator) ? operator : undefined;
  const knownPlan = planFilters.data?.plans.includes(planInput.trim()) ? planInput.trim() : undefined;

  const query: Omit<PlansParams, "limit" | "offset"> = {
    period: filters.period,
    uf: filters.uf,
    municipality: municipality ? [municipality] : undefined,
    service: basket.length > 0 ? [...basket].sort() : undefined,
    age: filters.age,
    sex: filters.sex,
    cd_operadora: knownOperator ? [knownOperator] : undefined,
    cd_plano: knownPlan ? [knownPlan] : undefined,
  };
  // The page belongs to one selection: any change to the selection starts again on the first page.
  const signature = JSON.stringify(query);
  const [paging, setPaging] = useState({ signature, page: 0 });
  const page = paging.signature === signature ? paging.page : 0;

  const plans = usePlans({ ...query, limit: PAGE_SIZE, offset: page * PAGE_SIZE }, ready && municipality !== undefined);

  const selectClass =
    "h-9 w-full min-w-0 rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20";

  return (
    <>
      <PageHeader
        title="Plans by city"
        description={`Municipality potential distributed across health plan operators and plans, in proportion to their beneficiaries in the ANS census. A stratum with fewer than ${MIN_CENSUS_SUPPORT} census members is thin; the figures pass when thin strata hold at most ${THIN_SHARE_MAX_PCT}% of the selection's beneficiaries, show a warning above that, and are unavailable when the period has no plan data.`}
      />
      <FilterBar fields={["period", "uf", "age", "sex"]} />

      <Section title="Selection">
        <div className="flex flex-col gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <QueryState query={municipalities} label="municipalities" compact dependsOn={meta}>
            {() =>
              municipalities.options && municipalities.options.length > 0 ? (
                <MunicipalityPicker options={municipalities.options} value={municipality} onChange={setFocusMunicipality} />
              ) : (
                <TileEmpty>No municipality matches the selected filters.</TileEmpty>
              )
            }
          </QueryState>
          <Basket selected={basket} onChange={setBasket} />
          <QueryState query={planFilters} label="operator and plan codes" compact dependsOn={meta}>
            {(codes) => (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label htmlFor="plans-operator" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
                  Operator
                  <select
                    id="plans-operator"
                    value={knownOperator ?? ""}
                    onChange={(event) => setOperator(event.target.value)}
                    className={selectClass}
                  >
                    <option value="">All operators</option>
                    {codes.operators.map((code) => (
                      <option key={code} value={code}>
                        {code}
                      </option>
                    ))}
                  </select>
                  {codes.operators.length === 0 && (
                    <span className="font-normal text-slate-500">This period has no operator or plan data.</span>
                  )}
                </label>
                <label htmlFor="plans-plan" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
                  Plan code
                  <input
                    id="plans-plan"
                    type="text"
                    list="plans-plan-codes"
                    value={planInput}
                    placeholder="All plans"
                    onChange={(event) => setPlanInput(event.target.value)}
                    className={selectClass}
                  />
                  <datalist id="plans-plan-codes">
                    {codes.plans.map((code) => (
                      <option key={code} value={code} />
                    ))}
                  </datalist>
                  {planInput.trim() !== "" && knownPlan === undefined && (
                    <span className="font-normal text-amber-800">
                      This plan code is not in the selected period, so all plans are shown.
                    </span>
                  )}
                </label>
              </div>
            )}
          </QueryState>
        </div>
      </Section>

      {municipality !== undefined && (
        <Section title="Potential by operator and plan">
          <QueryState query={plans} label="plans by city">
            {(response) => (
              <div className="flex flex-col gap-3">
                <GateMessage response={response} />
                {response.available && (
                  <>
                    <Totals response={response} />
                    <Coverage response={response} />
                    {response.rows.length === 0 ? (
                      <TileEmpty>No plan rows for this selection.</TileEmpty>
                    ) : (
                      <>
                        <PlanTable rows={response.rows} />
                        <Pager
                          page={page}
                          pages={Math.ceil(response.total / PAGE_SIZE)}
                          onPage={(next) => setPaging({ signature, page: next })}
                        />
                      </>
                    )}
                  </>
                )}
                <p className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <EvidenceBadge type="POST_STRATIFIED" />
                  Plan behavior is not modeled: every plan carries its municipality&apos;s rate for the same service, age
                  and sex, split in proportion to its beneficiaries. A plan figure is an allocation, not a prediction for
                  that plan.
                </p>
              </div>
            )}
          </QueryState>
        </Section>
      )}
    </>
  );
}
