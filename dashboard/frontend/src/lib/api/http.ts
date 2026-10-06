/**
 * The data source that reads the deployed dashboard API (dashboard/API.md). It implements the same
 * interface as the synthetic source, so no view changes when it is selected.
 */

import { buildExportFile } from "./export";
import type { DataSource } from "./source";
import type {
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

/** The most rows `/potential` returns in one response (its documented maximum `limit`). */
const POTENTIAL_LIMIT = 100000;
const READ_TIMEOUT_MS = 30000;
const UPLOAD_TIMEOUT_MS = 120000;

/** A failed request, with a message a user can read. `status` is 0 when the server was not reached. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type QueryValue = string | number | boolean | string[] | undefined | null;

function queryString(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === false) continue;
    if (Array.isArray(value)) value.forEach((item) => search.append(key, item));
    else search.append(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

/** FastAPI errors carry `detail` as a string or as a list of strings or validation objects. */
function detailMessages(body: unknown): string[] {
  if (!body || typeof body !== "object") return [];
  const { detail, reason } = body as { detail?: unknown; reason?: unknown };
  const messages: string[] = [];
  if (typeof detail === "string") messages.push(detail);
  else if (Array.isArray(detail)) {
    for (const item of detail) {
      if (typeof item === "string") messages.push(item);
      else if (item && typeof item === "object" && "msg" in item) {
        const { loc, msg } = item as { loc?: unknown[]; msg: unknown };
        const where = Array.isArray(loc) ? loc.filter((part) => part !== "body").join(".") : "";
        messages.push(where ? `${where}: ${String(msg)}` : String(msg));
      }
    }
  }
  if (typeof reason === "string") messages.push(reason);
  return messages;
}

async function readBody(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

async function send(url: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    // The session is an httpOnly cookie; same-origin sends it with every call through the /api rewrite.
    return await fetch(url, { ...init, signal: controller.signal, credentials: "same-origin" });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("The dashboard server took too long to answer.", 0);
    }
    throw new ApiError("The dashboard server could not be reached. Check the connection and try again.", 0);
  } finally {
    clearTimeout(timer);
  }
}

/** A 401 means the session expired or was revoked; the browser goes back to the login page. */
function sendToLogin() {
  if (typeof window !== "undefined" && window.location.pathname !== "/login") {
    const next = `${window.location.pathname}${window.location.search}`;
    // A full reload is intentional: it drops the TanStack Query cache so no data from the expired
    // session survives into the next one, which a client-side navigation would keep.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/login?next=${encodeURIComponent(next)}`);
  }
}

export function createHttpSource(baseUrl: string): DataSource {
  const base = baseUrl.replace(/\/+$/, "");

  async function get<T>(path: string, params: Record<string, QueryValue> = {}): Promise<{ body: T; response: Response }> {
    const response = await send(`${base}${path}${queryString(params)}`, { headers: { Accept: "application/json" } }, READ_TIMEOUT_MS);
    if (response.status === 401) {
      sendToLogin();
      throw new ApiError("Your session has expired. Sign in again.", 401);
    }
    if (!response.ok) {
      const messages = detailMessages(await readBody(response));
      throw new ApiError(
        `The dashboard server answered ${response.status}${messages.length ? `: ${messages.join("; ")}` : "."}`,
        response.status,
      );
    }
    return { body: (await response.json()) as T, response };
  }

  async function getPotential(filters: Filters): Promise<PotentialRow[]> {
    const { body, response } = await get<PotentialRow[]>("/potential", {
      period: filters.period,
      uf: filters.uf,
      municipality: filters.municipality,
      service: filters.service,
      age: filters.age,
      sex: filters.sex,
      limit: POTENTIAL_LIMIT,
    });
    // The full count is in X-Total-Count. If the header is ever missing, a response that fills the
    // limit is treated as possibly cut short.
    const header = response.headers.get("X-Total-Count");
    const total = header === null ? Number.NaN : Number(header);
    const truncated = Number.isFinite(total) ? total > body.length : body.length >= POTENTIAL_LIMIT;
    if (truncated) {
      throw new ApiError(
        "This selection is larger than the server returns at once, so totals would be incomplete. Narrow the filters.",
        206,
      );
    }
    return body;
  }

  async function getRankings(params: RankingParams): Promise<RankingRow[]> {
    const { body } = await get<RankingRow[]>("/rankings", {
      level: params.level,
      period: params.period,
      service: params.service,
      top_n: params.top_n,
      pareto: params.pareto,
    });
    return body;
  }

  return {
    getMeta: async () => (await get<Meta>("/meta")).body,

    getPotential,

    getRankings,

    // The backend has no export endpoint yet, so the file is built from the same rows the view shows.
    exportTable: async (request: ExportRequest) => {
      if (request.table === "potential") {
        return buildExportFile(request, await getPotential(request.filters), request.filters.period ?? "current");
      }
      return buildExportFile(request, await getRankings(request.params), request.params.period ?? "current");
    },

    getPlans: async (params: PlansParams) =>
      (
        await get<PlansResponse>("/plans", {
          period: params.period,
          uf: params.uf,
          municipality: params.municipality,
          service: params.service,
          age: params.age,
          sex: params.sex,
          cd_operadora: params.cd_operadora,
          cd_plano: params.cd_plano,
          limit: params.limit,
          offset: params.offset,
        })
      ).body,

    getPlanFilters: async (period?: string) => (await get<PlanFilters>("/plans/filters", { period })).body,

    getSegments: async (period?: string) => (await get<Segment[]>("/segments", { period })).body,

    getModels: async () => (await get<ModelCard[]>("/model")).body,

    getHealth: async () => (await get<Health>("/health")).body,

    uploadDataset: async (request: UploadRequest): Promise<UploadOutcome> => {
      const form = new FormData();
      form.append("file", request.file);
      if (request.label) form.append("label", request.label);
      // The key is sent with this request only; it is never stored by the app.
      const headers: Record<string, string> = { Accept: "application/json" };
      if (request.apiKey) headers["X-API-Key"] = request.apiKey;
      const response = await send(`${base}/datasets`, { method: "POST", body: form, headers }, UPLOAD_TIMEOUT_MS);
      const body = await readBody(response);
      if (response.ok) {
        const created = body as { period_code: string; rows_ingested: number };
        return { ok: true, period_code: created.period_code, rows_ingested: created.rows_ingested };
      }
      // A 401 is an expired or revoked session; send the browser back to the login page.
      if (response.status === 401) sendToLogin();
      const messages = detailMessages(body);
      return {
        ok: false,
        status: response.status,
        errors: messages.length ? messages : [`The server answered ${response.status}.`],
      };
    },
  };
}
