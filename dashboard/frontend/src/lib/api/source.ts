import { mockSource } from "./mock";
import type {
  ExportFile,
  ExportRequest,
  Filters,
  Meta,
  ModelCard,
  PlansResponse,
  PotentialRow,
  RankingParams,
  RankingRow,
  Segment,
} from "./types";

/**
 * Every view reads data through this interface. Switching from the mock to the
 * dashboard API means adding an HTTP implementation here; the views do not change.
 */
export type DataSource = {
  getMeta(): Promise<Meta>;
  getPotential(filters: Filters): Promise<PotentialRow[]>;
  getRankings(params: RankingParams): Promise<RankingRow[]>;
  /** The table a view shows, as a file. The backend export endpoint is still to be added. */
  exportTable(request: ExportRequest): Promise<ExportFile>;
  getPlans(period?: string): Promise<PlansResponse>;
  getSegments(period?: string): Promise<Segment[]>;
  getModels(): Promise<ModelCard[]>;
};

export const dataSource: DataSource = mockSource;
