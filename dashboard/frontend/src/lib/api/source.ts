import { mockSource } from "./mock";
import type {
  ExportFile,
  ExportRequest,
  Filters,
  Meta,
  ModelCard,
  PlanFilters,
  PlansParams,
  PlansResponse,
  PotentialRow,
  RankingParams,
  RankingRow,
  Segment,
  UploadOutcome,
  UploadRequest,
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
  getPlans(params: PlansParams): Promise<PlansResponse>;
  getPlanFilters(period?: string): Promise<PlanFilters>;
  getSegments(period?: string): Promise<Segment[]>;
  getModels(): Promise<ModelCard[]>;
  /** `POST /datasets`. Error responses come back as an outcome, not an exception, so the view can list them. */
  uploadDataset(request: UploadRequest): Promise<UploadOutcome>;
};

export const dataSource: DataSource = mockSource;
