import type { ReactNode } from "react";
import { BadgeKey, MeasureValue, formatNumber } from "@/components/evidence/evidence-badge";
import evidence from "@/lib/api/fixtures/final-model-evidence.json";
import type { Measure } from "@/lib/api/types";
import { serviceLabel } from "@/lib/domain";

/**
 * The out-of-time test and the metrics by service. The dashboard API does not serve them, and both
 * are frozen results that are never rescored, so they are read from
 * `src/lib/api/fixtures/final-model-evidence.json`, a copy of the committed decision record and
 * metrics file that names their paths and hashes.
 */

const MODEL_NAMES: Record<string, string> = {
  stratified_rate_benchmark: "Stratified rate benchmark",
  automl_champion: "AutoML champion",
  hgb_poisson: "Histogram Gradient Boosting (Poisson)",
  decision_tree: "Decision Tree",
  poisson_regression: "Poisson Regression",
  random_forest: "Random Forest",
  gradient_boosting: "Gradient Boosting",
};

const MONTH_LABELS: Record<string, string> = {
  "202508": "Aug",
  "202509": "Sep",
  "202510": "Oct",
  "202511": "Nov",
  "202512": "Dec",
};

const DIGITS = 4;

/** Error metrics compare predictions with observed rates, so they carry the Observed badge. */
function metric(value: number): Measure {
  return { value, evidence_type: "OBSERVED_DERIVED" };
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      {children}
    </div>
  );
}

export function OutOfTimeResult() {
  const test = evidence.out_of_time;
  const rows = [
    { model: test.selected_model, pooled: test.selected_pooled_mae, improvement: null, monthsWon: null },
    ...test.challengers.map((challenger) => ({
      model: challenger.model,
      pooled: challenger.pooled_mae,
      improvement: challenger.improvement,
      monthsWon: challenger.months_won,
    })),
  ];

  return (
    <Card title="Out-of-time test, August to December 2025">
      <p className="text-sm text-slate-700">
        Pre-registered and scored once, on five months no model had seen. A challenger had to beat the rate table by more
        than {formatNumber(test.margin, DIGITS)} and in at least {test.required_wins} of {test.months.length} months. None
        did, so the rate table is the final model.
      </p>
      <div className="relative overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[520px] text-left text-sm">
          <caption className="sr-only">Exposure-weighted MAE per model on August to December 2025</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Model</th>
              <th scope="col" className="px-3 py-2 font-medium">MAE, Aug to Dec</th>
              <th scope="col" className="px-3 py-2 font-medium">Against the table</th>
              <th scope="col" className="px-3 py-2 font-medium">Months won</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row) => (
              <tr key={row.model} className={row.improvement === null ? "bg-brand-50/60 font-medium" : undefined}>
                <td className="px-3 py-2">{MODEL_NAMES[row.model] ?? row.model}</td>
                <td className="px-3 py-2">
                  <MeasureValue measure={metric(row.pooled)} digits={DIGITS} compact />
                </td>
                <td className="whitespace-nowrap px-3 py-2 tabular-nums">
                  {row.improvement === null ? "Selected" : `${formatNumber(-row.improvement, DIGITS)} worse`}
                </td>
                <td className="px-3 py-2 tabular-nums">
                  {row.monthsWon === null ? "-" : `${row.monthsWon} of ${test.months.length}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <BadgeKey types={["OBSERVED_DERIVED"]} />
      <p className="text-xs text-slate-500">
        Rate table by month:{" "}
        {test.months
          .map((month) => `${MONTH_LABELS[month] ?? month} ${formatNumber(test.selected_mae_by_month[month as keyof typeof test.selected_mae_by_month], DIGITS)}`)
          .join(" · ")}
        . November and December look partly incomplete in the source data, which raises their error. Lower is better.
      </p>
    </Card>
  );
}

export function MetricsByService() {
  const metrics = evidence.metrics_by_service;
  const totalEvents = metrics.services.reduce((sum, row) => sum + row.observed_events, 0);
  const imaging = metrics.services.find((row) => row.service === "breast_imaging");
  const imagingShare = imaging && totalEvents > 0 ? (imaging.observed_events / totalEvents) * 100 : null;

  return (
    <Card title="Error by service">
      <p className="text-sm text-slate-700">
        The rate table&apos;s validation error for each service, from the July 2025 development rows in municipality-grouped
        folds. Each error is set beside the service&apos;s observed rate, because a small error on a rare service can still
        be large relative to it.
      </p>
      <div className="relative overflow-x-auto rounded-lg border border-slate-200">
        <table className="w-full min-w-[560px] text-left text-sm">
          <caption className="sr-only">Validation error of the rate table by service</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-medium">Service</th>
              <th scope="col" className="px-3 py-2 font-medium">MAE per 1,000</th>
              <th scope="col" className="px-3 py-2 font-medium">Observed rate per 1,000</th>
              <th scope="col" className="px-3 py-2 font-medium">Error relative to the rate</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {metrics.services.map((row) => (
              <tr key={row.service}>
                <td className="px-3 py-2">{serviceLabel(row.service)}</td>
                <td className="px-3 py-2">
                  <MeasureValue measure={metric(row.exposure_weighted_mae)} digits={DIGITS} compact />
                </td>
                <td className="px-3 py-2">
                  <MeasureValue measure={{ value: row.observed_rate_per_1000, evidence_type: "OBSERVED_DERIVED" }} digits={DIGITS} compact />
                </td>
                <td className="px-3 py-2 tabular-nums">{formatNumber(row.mae_to_observed_rate * 100, 0)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <BadgeKey types={["OBSERVED_DERIVED"]} />
      {imagingShare !== null && (
        <p className="text-xs text-slate-500">
          Breast imaging holds {formatNumber(imagingShare, 0)}% of the observed events, so it dominates any error pooled
          across services.
        </p>
      )}
    </Card>
  );
}
