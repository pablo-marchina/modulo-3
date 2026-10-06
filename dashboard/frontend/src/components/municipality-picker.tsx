"use client";

import type { MunicipalityOption } from "@/lib/api/hooks";

/** Chooses the municipality a detail view looks at, among those of the selected state. */
export function MunicipalityPicker({
  options,
  value,
  onChange,
}: {
  options: MunicipalityOption[];
  value: string | undefined;
  onChange: (municipality: string) => void;
}) {
  return (
    <label htmlFor="municipality-picker" className="flex min-w-0 flex-col gap-1 text-xs font-medium text-slate-600">
      Municipality
      <select
        id="municipality-picker"
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value)}
        className="h-9 w-full min-w-0 max-w-md rounded-md border border-slate-300 bg-white px-2 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20"
      >
        {options.map((option) => (
          <option key={option.cd_municipio} value={option.cd_municipio}>
            {option.nm_municipio} ({option.sg_uf}) · {option.cd_municipio}
          </option>
        ))}
      </select>
    </label>
  );
}

/**
 * The municipality to show: the one the user picked, when it is still among the options, otherwise
 * the one with the most expected events, so the view opens on a meaningful place.
 */
export function resolveMunicipality(options: MunicipalityOption[] | undefined, picked: string | undefined) {
  if (!options || options.length === 0) return undefined;
  if (picked && options.some((option) => option.cd_municipio === picked)) return picked;
  return options.reduce((best, option) => (option.rank < best.rank ? option : best)).cd_municipio;
}
