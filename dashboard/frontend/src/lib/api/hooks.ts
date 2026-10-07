"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dataSource } from "./source";
import type { ExportRequest, Filters, PlansParams, RankingParams, RankingRow, UploadRequest } from "./types";

export const queryKeys = {
  meta: ["meta"] as const,
  potential: (filters: Filters) => ["potential", filters] as const,
  rankings: (params: RankingParams) => ["rankings", params] as const,
  plans: (params: PlansParams) => ["plans", params] as const,
  planFilters: (period?: string) => ["plan-filters", period ?? "current"] as const,
  segments: (period?: string) => ["segments", period ?? "current"] as const,
  models: ["models"] as const,
  health: ["health"] as const,
};

export function useMeta() {
  return useQuery({ queryKey: queryKeys.meta, queryFn: () => dataSource.getMeta() });
}

/**
 * The filters with the reference period resolved: the selected period, or the current one
 * from the metadata when none is selected. `ready` is false until the metadata has loaded,
 * so views never query every period at once by accident.
 */
export function useResolvedFilters(filters: Filters) {
  const meta = useMeta();
  const current = meta.data?.periods.find((period) => period.is_current)?.period_code;
  const period = filters.period ?? current;
  // `meta` is returned so a view can show its error on the blocks that wait for the period.
  return { filters: { ...filters, period }, ready: period !== undefined, meta };
}

/**
 * The filters that select rows. "Values shown" only decides which values a view displays, so it
 * stays out of the request and the cache key: changing it never refetches the same rows.
 */
export function rowFilters(filters: Filters): Filters {
  const query = { ...filters };
  delete query.evidence_type;
  return query;
}

export function usePotential(filters: Filters, enabled = true) {
  const query = rowFilters(filters);
  return useQuery({
    queryKey: queryKeys.potential(query),
    queryFn: () => dataSource.getPotential(query),
    enabled,
  });
}

export function useRankings(params: RankingParams, enabled = true) {
  return useQuery({
    queryKey: queryKeys.rankings(params),
    queryFn: () => dataSource.getRankings(params),
    enabled,
  });
}

export type MunicipalityOption = {
  cd_municipio: string;
  nm_municipio: string;
  sg_uf: string;
  /** Position by expected events in the period, used to pick a sensible default. */
  rank: number;
};

/**
 * The municipalities of a period, optionally restricted to one state, ordered by name. Read from
 * the city ranking, which has one row per municipality, so the list never needs the cell table.
 */
export function useMunicipalityOptions(period: string | undefined, uf: string | undefined) {
  const rankings = useRankings({ level: "city", period }, period !== undefined);
  const options: MunicipalityOption[] | undefined = rankings.data
    ?.filter((row): row is RankingRow & { cd_municipio: string } => row.cd_municipio !== null)
    .filter((row) => !uf || row.sg_uf === uf)
    .map((row) => ({
      cd_municipio: row.cd_municipio,
      nm_municipio: row.nm_municipio ?? row.cd_municipio,
      sg_uf: row.sg_uf ?? "",
      rank: row.rank,
    }))
    .sort((a, b) => a.nm_municipio.localeCompare(b.nm_municipio, "pt-BR"));
  return { ...rankings, options };
}

export function useExportTable() {
  return useMutation({ mutationFn: (request: ExportRequest) => dataSource.exportTable(request) });
}

export function usePlans(params: PlansParams, enabled = true) {
  return useQuery({ queryKey: queryKeys.plans(params), queryFn: () => dataSource.getPlans(params), enabled });
}

export function usePlanFilters(period: string | undefined, enabled = true) {
  return useQuery({
    queryKey: queryKeys.planFilters(period),
    queryFn: () => dataSource.getPlanFilters(period),
    enabled,
  });
}

export function useSegments(period: string | undefined, enabled = true) {
  return useQuery({
    queryKey: queryKeys.segments(period),
    queryFn: () => dataSource.getSegments(period),
    enabled,
  });
}

/**
 * Uploads a month. After a successful upload every cached query is refreshed, so the new period
 * appears in the period selector and in every view without a page reload.
 */
export function useUploadDataset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: UploadRequest) => dataSource.uploadDataset(request),
    onSuccess: (outcome) => {
      if (outcome.ok) void queryClient.invalidateQueries();
    },
  });
}

export function useModels() {
  return useQuery({ queryKey: queryKeys.models, queryFn: () => dataSource.getModels() });
}

export function useHealth() {
  return useQuery({ queryKey: queryKeys.health, queryFn: () => dataSource.getHealth() });
}
