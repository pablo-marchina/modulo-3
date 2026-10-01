"use client";

import { useQuery } from "@tanstack/react-query";
import { dataSource } from "./source";
import type { Filters, RankingParams } from "./types";

export const queryKeys = {
  meta: ["meta"] as const,
  potential: (filters: Filters) => ["potential", filters] as const,
  rankings: (params: RankingParams) => ["rankings", params] as const,
  plans: (period?: string) => ["plans", period ?? "current"] as const,
  segments: (period?: string) => ["segments", period ?? "current"] as const,
  models: ["models"] as const,
};

export function useMeta() {
  return useQuery({ queryKey: queryKeys.meta, queryFn: () => dataSource.getMeta() });
}

export function usePotential(filters: Filters, enabled = true) {
  return useQuery({
    queryKey: queryKeys.potential(filters),
    queryFn: () => dataSource.getPotential(filters),
    enabled,
  });
}

export function useRankings(params: RankingParams) {
  return useQuery({ queryKey: queryKeys.rankings(params), queryFn: () => dataSource.getRankings(params) });
}

export function usePlans(period?: string) {
  return useQuery({ queryKey: queryKeys.plans(period), queryFn: () => dataSource.getPlans(period) });
}

export function useSegments(period?: string) {
  return useQuery({ queryKey: queryKeys.segments(period), queryFn: () => dataSource.getSegments(period) });
}

export function useModels() {
  return useQuery({ queryKey: queryKeys.models, queryFn: () => dataSource.getModels() });
}
