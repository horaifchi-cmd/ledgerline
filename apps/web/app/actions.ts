"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import {
  addAnalysisNote,
  addWatchlistItem,
  askCopilot,
  createAnalysis,
  deleteAnalysis,
  regenerateAnalysis,
  removeWatchlistItem,
  updateAnalysis,
  reorderWatchlist,
  restoreAnalysis,
  updateProfile,
  userMessage,
} from "@/lib/api";
import { getSession } from "@/lib/session";
import type { CopilotAnswer, Depth, FieldErrors, SaveState, Timeframe } from "@/lib/types";

export type WatchlistState = {
  status: "idle" | "success" | "error";
  message: string;
};

export type GenerateState = {
  status: "idle" | "error";
  message: string;
};

export type CopilotState = {
  status: "idle" | "success" | "error";
  answer: CopilotAnswer | null;
  message: string;
};

const TIMEFRAMES = new Set<Timeframe>(["1D", "4H", "1H", "30m", "15m"]);
const DEPTHS = new Set<Depth>(["basic", "deep", "advanced"]);

function refreshWorkspace(symbol: string) {
  revalidatePath("/");
  revalidatePath("/search");
  revalidatePath("/analyses");
  revalidatePath("/history");
  revalidatePath("/settings");
  revalidatePath(`/analysis/${symbol}`);
}

export async function generateAnalysisAction(
  _previous: GenerateState,
  formData: FormData,
): Promise<GenerateState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };

  const symbol = String(formData.get("symbol") ?? "").trim().toUpperCase();
  const timeframe = String(formData.get("timeframe") ?? "") as Timeframe;
  const depth = String(formData.get("depth") ?? "") as Depth;
  const idempotencyKey = String(formData.get("idempotencyKey") ?? "").trim();

  if (!/^[A-Z][A-Z0-9.\-]{0,9}$/.test(symbol)) {
    return { status: "error", message: "That symbol is not valid. Nothing was charged." };
  }
  if (!TIMEFRAMES.has(timeframe) || !DEPTHS.has(depth)) {
    return { status: "error", message: "Choose a supported timeframe and depth. Nothing was charged." };
  }
  if (idempotencyKey.length < 8 || idempotencyKey.length > 200) {
    return { status: "error", message: "The retry key was malformed. Reload and try again." };
  }

  let analysisId: string;
  try {
    const created = await createAnalysis({ symbol, timeframe, depth, idempotencyKey });
    analysisId = created.id;
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }

  refreshWorkspace(symbol);
  redirect(`/analyses/${analysisId}`);
}

export async function askCopilotAction(
  _previous: CopilotState,
  formData: FormData,
): Promise<CopilotState> {
  const session = await getSession();
  if (!session) return { status: "error", answer: null, message: "Your session expired. Sign in again to continue." };

  const analysisId = String(formData.get("analysisId") ?? "").trim();
  const question = String(formData.get("question") ?? "").trim();
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(analysisId)) {
    return { status: "error", answer: null, message: "That analysis reference was malformed." };
  }
  if (question.length < 3 || question.length > 300) {
    return { status: "error", answer: null, message: "Ask a question of 3 to 300 characters." };
  }

  try {
    const answer = await askCopilot(analysisId, question);
    return { status: "success", answer, message: "" };
  } catch (error) {
    return { status: "error", answer: null, message: userMessage(error) };
  }
}

export async function toggleWatchlistAction(
  _previous: WatchlistState,
  formData: FormData,
): Promise<WatchlistState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };

  const symbol = String(formData.get("symbol") ?? "").trim().toUpperCase();
  const intent = String(formData.get("intent") ?? "add");
  if (!/^[A-Z][A-Z0-9.\-]{0,9}$/.test(symbol)) {
    return { status: "error", message: "That symbol is not valid." };
  }

  try {
    if (intent === "remove") {
      await removeWatchlistItem(symbol);
      refreshWorkspace(symbol);
      return { status: "success", message: `${symbol} removed from your watchlist.` };
    }
    await addWatchlistItem(symbol);
    refreshWorkspace(symbol);
    return { status: "success", message: `${symbol} added to your watchlist.` };
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
}

export async function reorderWatchlistAction(symbols: string[]): Promise<WatchlistState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };

  const normalized = symbols.map((symbol) => String(symbol).trim().toUpperCase());
  if (
    normalized.length > 500 ||
    new Set(normalized).size !== normalized.length ||
    normalized.some((symbol) => !/^[A-Z][A-Z0-9.\-]{0,9}$/.test(symbol))
  ) {
    return { status: "error", message: "That order was not valid. Nothing changed." };
  }

  try {
    await reorderWatchlist(normalized);
    refreshWorkspace(normalized[0] ?? "");
    return { status: "success", message: "Watchlist order saved." };
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
}

function parseNumber(raw: FormDataEntryValue | null, label: string, errors: FieldErrors, key: keyof FieldErrors) {
  const text = String(raw ?? "").trim();
  if (!text) return null;
  const value = Number(text);
  if (!Number.isFinite(value) || value <= 0) {
    errors[key] = `${label} must be a positive number.`;
    return null;
  }
  return value;
}

export async function saveProfileAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };

  const errors: FieldErrors = {};
  const timezone = String(formData.get("timezone") ?? "").trim();
  const defaultTimeframe = String(formData.get("defaultTimeframe") ?? "") as Timeframe;
  const defaultDepth = String(formData.get("defaultDepth") ?? "") as Depth;
  const risk = parseNumber(formData.get("riskPerTrade"), "Risk per trade", errors, "riskPerTrade");
  const maxPosition = parseNumber(formData.get("maxPositionPct"), "Max position", errors, "maxPositionPct");

  if (!timezone) errors.timezone = "Choose a timezone.";
  if (!TIMEFRAMES.has(defaultTimeframe)) errors.defaultTimeframe = "Choose a supported timeframe.";
  if (!DEPTHS.has(defaultDepth)) errors.defaultDepth = "Choose a supported depth.";
  if (maxPosition === null) errors.maxPositionPct = "Enter a max position.";
  if (maxPosition !== null && maxPosition > 100) errors.maxPositionPct = "Max position must be 100% or less.";
  if (risk !== null && risk > 10_000_000) errors.riskPerTrade = "Risk per trade is too large.";

  if (Object.keys(errors).length > 0) {
    return { status: "error", message: "Check the highlighted fields.", errors };
  }

  const riskText = String(formData.get("riskPerTrade") ?? "").trim();
  try {
    await updateProfile({
      timezone,
      defaultTimeframe,
      defaultDepth,
      riskPerTrade: riskText ? risk : undefined,
      clearRiskPerTrade: riskText.length === 0,
      maxPositionPct: maxPosition as number,
    });
    revalidatePath("/", "layout");
    return { status: "success", message: "Preferences saved and applied to new analyses." };
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
}

const ANALYSIS_ID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function analysisReference(formData: FormData): string {
  return String(formData.get("analysisId") ?? "").trim();
}

function normalizeCopy(value: FormDataEntryValue | null): string {
  return String(value ?? "").replace(/\s+/g, " ").trim();
}

export async function renameAnalysisAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };
  const analysisId = analysisReference(formData);
  if (!ANALYSIS_ID_RE.test(analysisId)) return { status: "error", message: "That analysis reference was malformed." };
  const title = normalizeCopy(formData.get("title"));
  if (!title) return { status: "error", message: "Give this analysis a title.", errors: { title: "A title is required." } };
  if (title.length > 120) {
    return { status: "error", message: "That title is too long.", errors: { title: "Use 120 characters or fewer." } };
  }
  try {
    await updateAnalysis(analysisId, title);
  } catch (error) {
    return { status: "error", message: userMessage(error), errors: { title: userMessage(error) } };
  }
  revalidatePath("/history");
  revalidatePath("/analyses");
  revalidatePath(`/analyses/${analysisId}`);
  return { status: "success", message: "Title saved to this analysis." };
}

export async function deleteAnalysisAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };
  const analysisId = analysisReference(formData);
  if (!ANALYSIS_ID_RE.test(analysisId)) return { status: "error", message: "That analysis reference was malformed." };
  try {
    await deleteAnalysis(analysisId);
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
  revalidatePath("/history");
  revalidatePath("/analyses");
  revalidatePath(`/analyses/${analysisId}`);
  redirect("/history?deleted=1");
}

export async function restoreAnalysisAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };
  const analysisId = analysisReference(formData);
  if (!ANALYSIS_ID_RE.test(analysisId)) return { status: "error", message: "That analysis reference was malformed." };
  try {
    await restoreAnalysis(analysisId);
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
  revalidatePath("/history");
  revalidatePath("/analyses");
  revalidatePath(`/analyses/${analysisId}`);
  return { status: "success", message: "Analysis restored to your library." };
}

export async function addAnalysisNoteAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };
  const analysisId = analysisReference(formData);
  if (!ANALYSIS_ID_RE.test(analysisId)) return { status: "error", message: "That analysis reference was malformed." };
  const body = normalizeCopy(formData.get("body"));
  if (body.length < 1) {
    return { status: "error", message: "Write a note before saving.", errors: { body: "A note is required." } };
  }
  if (body.length > 2000) {
    return { status: "error", message: "That note is too long.", errors: { body: "Use 2,000 characters or fewer." } };
  }
  try {
    await addAnalysisNote(analysisId, body);
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
  revalidatePath(`/analyses/${analysisId}`);
  revalidatePath("/history");
  return { status: "success", message: "Note saved to the latest version." };
}

export async function regenerateAnalysisAction(
  _previous: SaveState,
  formData: FormData,
): Promise<SaveState> {
  const session = await getSession();
  if (!session) return { status: "error", message: "Your session expired. Sign in again to continue." };
  const analysisId = analysisReference(formData);
  if (!ANALYSIS_ID_RE.test(analysisId)) return { status: "error", message: "That analysis reference was malformed." };
  const timeframe = String(formData.get("timeframe") ?? "") as Timeframe;
  const depth = String(formData.get("depth") ?? "") as Depth;
  const idempotencyKey = String(formData.get("idempotencyKey") ?? "").trim();
  if (!TIMEFRAMES.has(timeframe) || !DEPTHS.has(depth)) {
    return { status: "error", message: "Choose a supported timeframe and depth. Nothing was charged." };
  }
  if (idempotencyKey.length < 8 || idempotencyKey.length > 200) {
    return { status: "error", message: "The retry key was malformed. Reload and try again." };
  }
  try {
    await regenerateAnalysis(analysisId, { timeframe, depth, idempotencyKey });
  } catch (error) {
    return { status: "error", message: userMessage(error) };
  }
  revalidatePath("/history");
  revalidatePath("/analyses");
  revalidatePath(`/analyses/${analysisId}`);
  return { status: "success", message: "New immutable version added. The prior version is unchanged." };
}
