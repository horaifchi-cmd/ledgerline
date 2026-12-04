import { cookies } from "next/headers";
import { cache } from "react";

import { SESSION_COOKIE } from "./session-token.mjs";
import type {
  Instrument,
  Me,
  Profile,
  ProfilePatch,
  SearchResponse,
  Watchlist,
  Meta,
  Usage,
  BarsResponse,
  Timeframe,
  AnalysisCreate,
  AnalysisDetail,
  AnalysisPreview,
  AnalysisHistory,
  AnalysisHistoryQuery,
  AnalysisNote,
  AnalysisRegenerate,
  AnalysisCompare,
  CopilotAnswer,
} from "./types";

import type { ChartContext } from "./chart-facts.mjs";

import { apiTimeout } from "./api-timeout.mjs";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";
const TIMEOUT_MS = apiTimeout(6_000);
// Generating a report may wait on up to three model calls, which the API keeps
// within 225 seconds. Giving up early would hide a run the API still completes and charges.
const GENERATION_TIMEOUT_MS = 240_000;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function cookieHeader(): Promise<string> {
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value;
  return token ? `${SESSION_COOKIE}=${token}` : "";
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = TIMEOUT_MS): Promise<T> {
  const headers = new Headers(init.headers);
  const cookie = await cookieHeader();
  if (cookie) headers.set("cookie", cookie);
  headers.set("accept", "application/json");
  if (init.body !== undefined) headers.set("content-type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (error) {
    if (timeoutMs !== TIMEOUT_MS && error instanceof Error && error.name === "TimeoutError") {
      throw new ApiError(
        504,
        "generation_timeout",
        "This report is taking longer than expected. Check History before running it again.",
      );
    }
    throw new ApiError(
      503,
      "api_unavailable",
      "The workspace API is not reachable. Nothing changed.",
    );
  }

  if (!response.ok) {
    let code = "api_error";
    let message = "That request failed. Nothing changed.";
    try {
      const payload = (await response.json()) as { detail?: unknown };
      const detail = payload.detail;
      if (detail && typeof detail === "object" && !Array.isArray(detail)) {
        const record = detail as Record<string, unknown>;
        if (typeof record.code === "string") code = record.code;
        if (typeof record.message === "string") message = record.message;
      }
    } catch {
      // Keep the generic copy; never surface a raw upstream body.
    }
    throw new ApiError(response.status, code, message);
  }

  return (await response.json()) as T;
}

async function requestText(path: string): Promise<string> {
  const headers = new Headers();
  const cookie = await cookieHeader();
  if (cookie) headers.set("cookie", cookie);
  headers.set("accept", "text/markdown");

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers,
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new ApiError(503, "api_unavailable", "The workspace API is not reachable. Nothing changed.");
  }

  if (!response.ok) {
    let code = "api_error";
    let message = "That request failed. Nothing changed.";
    try {
      const payload = (await response.json()) as { detail?: unknown };
      const detail = payload.detail;
      if (detail && typeof detail === "object" && !Array.isArray(detail)) {
        const record = detail as Record<string, unknown>;
        if (typeof record.code === "string") code = record.code;
        if (typeof record.message === "string") message = record.message;
      }
    } catch {
      // Keep the generic copy; never surface a raw upstream body.
    }
    throw new ApiError(response.status, code, message);
  }

  return response.text();
}

export const getMe = cache(async (): Promise<Me> => request<Me>("/v1/me"));

export const getMeta = cache(async (): Promise<Meta> => request<Meta>("/v1/meta"));

export const getUsage = cache(async (): Promise<Usage> => request<Usage>("/v1/usage"));

export const getInstruments = cache(
  async (): Promise<Instrument[]> =>
    (await request<SearchResponse>("/v1/instruments?limit=100")).items,
);

export function searchInstruments(query: string, type: "all" | "stock" | "etf" = "all", limit = 50): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query, type, limit: String(limit) });
  return request<SearchResponse>(`/v1/instruments?${params.toString()}`);
}

export const getInstrument = cache(
  async (symbol: string): Promise<Instrument> =>
    request<Instrument>(`/v1/instruments/${encodeURIComponent(symbol.toUpperCase())}`),
);

export function getBars(symbol: string, timeframe: Timeframe, limit = 300): Promise<BarsResponse> {
  const params = new URLSearchParams({ timeframe, limit: String(limit) });
  return request<BarsResponse>(
    `/v1/instruments/${encodeURIComponent(symbol.toUpperCase())}/bars?${params.toString()}`,
  );
}

export const getWatchlist = cache(async (): Promise<Watchlist> => request<Watchlist>("/v1/watchlist"));

function historyQueryString(query: AnalysisHistoryQuery): string {
  const params = new URLSearchParams();
  if (query.q) params.set("q", query.q);
  if (query.symbol) params.set("symbol", query.symbol);
  if (query.timeframe) params.set("timeframe", query.timeframe);
  if (query.depth) params.set("depth", query.depth);
  if (query.status) params.set("status", query.status);
  if (query.includeDeleted) params.set("includeDeleted", "true");
  if (query.cursor) params.set("cursor", query.cursor);
  if (query.limit) params.set("limit", String(query.limit));
  const encoded = params.toString();
  return encoded ? `?${encoded}` : "";
}

export function getAnalyses(query: AnalysisHistoryQuery = {}): Promise<AnalysisHistory> {
  return request<AnalysisHistory>(`/v1/analyses${historyQueryString(query)}`);
}

export function updateAnalysis(analysisId: string, title: string): Promise<AnalysisDetail> {
  return request<AnalysisDetail>(`/v1/analyses/${encodeURIComponent(analysisId)}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
}

export function deleteAnalysis(analysisId: string): Promise<AnalysisDetail> {
  return request<AnalysisDetail>(`/v1/analyses/${encodeURIComponent(analysisId)}`, {
    method: "DELETE",
  });
}

export function restoreAnalysis(analysisId: string): Promise<AnalysisDetail> {
  return request<AnalysisDetail>(`/v1/analyses/${encodeURIComponent(analysisId)}/restore`, {
    method: "POST",
  });
}

export function getAnalysisNotes(analysisId: string): Promise<{ items: AnalysisNote[] }> {
  return request<{ items: AnalysisNote[] }>(`/v1/analyses/${encodeURIComponent(analysisId)}/notes`);
}

export function addAnalysisNote(analysisId: string, body: string): Promise<AnalysisNote> {
  return request<AnalysisNote>(`/v1/analyses/${encodeURIComponent(analysisId)}/notes`, {
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export function regenerateAnalysis(analysisId: string, input: AnalysisRegenerate): Promise<AnalysisDetail> {
  return request<AnalysisDetail>(`/v1/analyses/${encodeURIComponent(analysisId)}/regenerate`, {
    method: "POST",
    headers: { "idempotency-key": input.idempotencyKey ?? crypto.randomUUID() },
    body: JSON.stringify({ timeframe: input.timeframe, depth: input.depth }),
  }, GENERATION_TIMEOUT_MS);
}

export function compareAnalysis(analysisId: string, fromVersion: number, toVersion: number): Promise<AnalysisCompare> {
  const params = new URLSearchParams({ from: String(fromVersion), to: String(toVersion) });
  return request<AnalysisCompare>(`/v1/analyses/${encodeURIComponent(analysisId)}/compare?${params.toString()}`);
}

export function exportAnalysisMarkdown(analysisId: string): Promise<string> {
  return requestText(`/v1/analyses/${encodeURIComponent(analysisId)}/export.md`);
}

export const getAnalysis = cache(
  async (analysisId: string): Promise<AnalysisDetail> =>
    request<AnalysisDetail>(`/v1/analyses/${encodeURIComponent(analysisId)}`),
);

/** A report preview: computed, not saved, and free of charge. */
export function getAnalysisPreview(symbol: string, timeframe: Timeframe, depth: "basic"): Promise<AnalysisPreview> {
  const params = new URLSearchParams({ timeframe, depth });
  return request<AnalysisPreview>(`/v1/analysis/${encodeURIComponent(symbol)}?${params.toString()}`);
}

/** The chart page's readings, from the report engine. */
export function getChartContext(symbol: string): Promise<ChartContext> {
  return request<ChartContext>(`/v1/instruments/${encodeURIComponent(symbol)}/context`);
}

export function deleteAccount(confirm: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>("/v1/me", { method: "DELETE", body: JSON.stringify({ confirm }) });
}

export function createAnalysis(input: AnalysisCreate): Promise<AnalysisDetail> {
  return request<AnalysisDetail>("/v1/analyses", {
    method: "POST",
    headers: { "idempotency-key": input.idempotencyKey },
    body: JSON.stringify({
      symbol: input.symbol,
      timeframe: input.timeframe,
      depth: input.depth,
    }),
  }, GENERATION_TIMEOUT_MS);
}

export function askCopilot(analysisId: string, question: string): Promise<CopilotAnswer> {
  return request<CopilotAnswer>(`/v1/analyses/${encodeURIComponent(analysisId)}/copilot`, {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}

export function updateProfile(patch: ProfilePatch): Promise<Profile> {
  return request<Profile>("/v1/profile", {
    method: "PATCH",
    body: JSON.stringify(patch),
    headers: { "idempotency-key": crypto.randomUUID() },
  });
}

export function reorderWatchlist(symbols: string[]): Promise<Watchlist> {
  return request<Watchlist>("/v1/watchlist/order", {
    method: "PUT",
    body: JSON.stringify({ symbols }),
    headers: { "idempotency-key": crypto.randomUUID() },
  });
}

export function addWatchlistItem(symbol: string): Promise<Watchlist> {
  return request<Watchlist>("/v1/watchlist/items", {
    method: "POST",
    body: JSON.stringify({ symbol }),
    headers: { "idempotency-key": crypto.randomUUID() },
  });
}

export function removeWatchlistItem(symbol: string): Promise<Watchlist> {
  return request<Watchlist>(`/v1/watchlist/items/${encodeURIComponent(symbol.toUpperCase())}`, {
    method: "DELETE",
    headers: { "idempotency-key": crypto.randomUUID() },
  });
}

export function userMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return "That did not save. Nothing changed.";
  switch (error.code) {
    case "unauthorized":
    case "session_not_configured":
      return "Your session expired. Sign in again to continue.";
    case "watchlist_limit":
      return error.message;
    case "not_entitled":
      return "Advanced depth is not included in your current plan.";
    case "instrument_not_found":
      return "That symbol is not in the supported universe.";
    case "provider_unmapped":
      return "That symbol has no verified quote mapping yet.";
    case "bars_unavailable":
      return "No bar series is loaded for that timeframe. Nothing was estimated.";
    case "bars_inconsistent":
      return "Stored bars mix sources or adjustment states. Nothing was estimated.";
    case "insufficient_credits":
      return "There are not enough credits for this run. Nothing was charged.";
    case "insufficient_history":
      return "Stored history is below the 260 closed bars required. Nothing was estimated or charged.";
    case "question_invalid":
    return "Ask a plain-text question of 3–300 characters about this stored analysis.";
  case "report_unavailable":
    return "That report has no findings to answer from.";
  case "idempotency_key_required":
      return "The run request was missing its retry key. Nothing changed.";
    case "copilot_limit":
      return error.message;
    case "timeframe_not_entitled":
      return "That timeframe is not included in your current plan.";
    case "depth_not_entitled":
      return "That depth is not included in your current plan.";
    case "database_unavailable":
    case "api_unavailable":
      return "The workspace API is unavailable. Nothing changed.";
    default:
      return error.message || "That did not save. Nothing changed.";
  }
}
