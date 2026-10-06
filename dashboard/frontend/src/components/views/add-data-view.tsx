"use client";

import { useState, type FormEvent } from "react";
import { PageHeader, Section } from "@/components/layout/wireframe";
import { QueryState } from "@/components/query-state";
import { useHealth, useMeta, useUploadDataset } from "@/lib/api/hooks";
import type { UploadOutcome } from "@/lib/api/types";

const REQUIRED_COLUMNS =
  "CD_MUNICIPIO_BENEFICIARIO, SG_UF_BENEFICIARIO, category, age_bucket, SEXO, QT_BENEFICIARIO_ATIVO, claim_count, rate_per_1000, reference_month";

const STATUS_TITLES: Record<number, string> = {
  401: "Your session has expired. Sign in again, then upload.",
  403: "Your account cannot upload months. An admin account is required.",
  409: "This month is already loaded.",
  422: "The file was not accepted. Fix the points below and upload it again.",
  503: "Uploads are turned off on the public site. Load new months from a local deployment.",
};

function OutcomeMessage({ outcome, labelOf }: { outcome: UploadOutcome; labelOf: (period: string) => string }) {
  if (outcome.ok) {
    return (
      <div role="status" className="flex flex-col gap-1 rounded-lg border border-accent-200 bg-accent-50 p-4 text-sm text-accent-900">
        <p className="font-semibold">{labelOf(outcome.period_code)} was added.</p>
        <p>It is now available in the reference period selector of every view.</p>
      </div>
    );
  }
  return (
    <div role="alert" className="flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900">
      <p className="font-semibold">{STATUS_TITLES[outcome.status] ?? "The upload failed. Try again later."}</p>
      <ul className="flex list-disc flex-col gap-1 pl-5">
        {outcome.errors.map((error, index) => (
          // The server may repeat a message, so the position is the only stable key.
          <li key={index} className="break-words">
            {error}
          </li>
        ))}
      </ul>
    </div>
  );
}

function UploadForm() {
  const meta = useMeta();
  const upload = useUploadDataset();
  const health = useHealth();
  // The public site has uploads turned off. Saying so up front, with the form disabled, spares the
  // reader a file pick and an API key that can only end in a refusal.
  const uploadsOff = health.data?.uploads === false;
  const [file, setFile] = useState<File | null>(null);
  const [label, setLabel] = useState("");
  const [apiKey, setApiKey] = useState("");

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file) return;
    upload.mutate({ file, label: label.trim() || undefined, apiKey: apiKey || undefined });
  };

  const labelOf = (period: string) => meta.data?.periods.find((item) => item.period_code === period)?.label ?? period;
  const inputClass =
    "h-9 w-full min-w-0 rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20";

  return (
    <div className="flex flex-col gap-3">
      {uploadsOff && (
        <p role="status" className="rounded-lg border border-slate-300 bg-slate-50 p-4 text-sm text-slate-800">
          <span className="font-semibold">Uploads are turned off on this public site.</span> New months are loaded from a
          deployment the team runs, where the same checks apply, so the periods above are the ones loaded and checked.
        </p>
      )}
      <form onSubmit={submit} className="flex flex-col gap-4 surface p-5">
        <fieldset disabled={uploadsOff} className="flex min-w-0 flex-col gap-4 disabled:opacity-60">
          <label htmlFor="upload-file" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
            Month file (CSV)
            <input
              id="upload-file"
              type="file"
              accept=".csv,text/csv"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              className="block w-full min-w-0 text-sm text-slate-900 file:mr-3 file:rounded-md file:border file:border-slate-300 file:bg-slate-50 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-slate-800"
            />
          </label>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label htmlFor="upload-label" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
              Label (optional)
              <input
                id="upload-label"
                type="text"
                value={label}
                maxLength={64}
                placeholder="For example, August 2025"
                onChange={(event) => setLabel(event.target.value)}
                className={inputClass}
              />
            </label>
            <label htmlFor="upload-key" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
              API key (optional)
              <input
                id="upload-key"
                type="password"
                value={apiKey}
                autoComplete="off"
                placeholder="Not needed when signed in"
                onChange={(event) => setApiKey(event.target.value)}
                className={inputClass}
              />
            </label>
          </div>
          <p className="text-xs text-slate-500">
            Your signed-in admin account authorizes the upload. The API key is only an alternative for scripts: leave it
            blank when you are signed in. Either way it is sent with this request only and is never stored by the app.
          </p>
          <div>
            <button
              type="submit"
              disabled={!file || upload.isPending}
              className="rounded-md bg-brand-700 px-4 py-2 text-sm font-medium text-white hover:bg-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {upload.isPending ? "Uploading..." : "Upload month"}
            </button>
          </div>
        </fieldset>
      </form>

      {upload.isError && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          The upload could not reach the server. Check the connection and try again.
        </div>
      )}
      {upload.data && <OutcomeMessage outcome={upload.data} labelOf={labelOf} />}
    </div>
  );
}

export function AddDataView() {
  const meta = useMeta();

  return (
    <>
      <PageHeader
        title="Add new data"
        description="Load a new reference month built from ANS open data. The month is validated and scored by the server before it becomes available in the period selector."
      />

      <Section title="Periods already loaded">
        <QueryState query={meta} label="periods">
          {(data) => (
            <ul className="flex flex-wrap gap-2">
              {data.periods.map((period) => (
                <li
                  key={period.period_code}
                  className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-800"
                >
                  {period.label}
                  {period.is_current && <span className="ml-2 text-xs font-medium text-brand-700">current</span>}
                </li>
              ))}
            </ul>
          )}
        </QueryState>
      </Section>

      <Section title="Upload a month">
        <div className="flex flex-col gap-2 text-sm text-slate-600">
          <p>
            One CSV per month, in the shape of the modeling table plus a <code className="font-mono">reference_month</code>{" "}
            column (YYYYMM). Required columns:
          </p>
          <p className="break-words rounded-md bg-slate-100 px-3 py-2 font-mono text-xs text-slate-700">{REQUIRED_COLUMNS}</p>
          <p>
            Only ANS-derived data is accepted. The server checks every row, scores the month with the model fitted on July
            2025, and lists every problem it finds.
          </p>
        </div>
        <UploadForm />
      </Section>
    </>
  );
}
