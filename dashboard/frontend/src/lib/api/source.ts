import { createHttpSource } from "./http";
import { mockSource } from "./mock";
import type {
  ExportFile,
  ExportRequest,
  Filters,
  Health,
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
 * Every view reads data through this interface. The HTTP source reads the dashboard API and the
 * synthetic source stands in for it; the views do not know which one is in use.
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
  getHealth(): Promise<Health>;
  /** `POST /datasets`. Error responses come back as an outcome, not an exception, so the view can list them. */
  uploadDataset(request: UploadRequest): Promise<UploadOutcome>;
};

/**
 * The dashboard API base URL, read at build time. When it is set the app reads the live API through
 * the /api rewrite in next.config.ts; when it is not, it runs on the synthetic source and says so on
 * screen.
 */
const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || undefined;

export const usesSyntheticData = API_BASE_URL === undefined;

export const dataSource: DataSource = API_BASE_URL ? createHttpSource("/api") : mockSource;
