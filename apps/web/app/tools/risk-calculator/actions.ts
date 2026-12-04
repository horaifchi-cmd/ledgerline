"use server";

import { getAnalysisPreview } from "@/lib/api";
import { normalizeTicker } from "@/lib/position-size.mjs";
import { getSession } from "@/lib/session";

export type AtrLookup =
  | { status: "signed_out" }
  | { status: "unavailable" }
  | { status: "ok"; ticker: string; atr: number; last: number; asOf: string; evidenceId: string };

/**
 * Prices are shown only to signed-in readers: no market-data licence allows
 * public display yet, so this returns nothing to a visitor.
 */
export async function lookUpAtr(input: string): Promise<AtrLookup> {
  const ticker = normalizeTicker(input);
  if (!ticker) return { status: "unavailable" };
  if (!(await getSession())) return { status: "signed_out" };
  try {
    const preview = await getAnalysisPreview(ticker, "1D", "basic");
    const facts = preview.report?.facts;
    if (!facts?.volatility?.atr14 || !preview.dataAsOf) return { status: "unavailable" };
    return { status: "ok", ticker, atr: facts.volatility.atr14, last: facts.price.last, asOf: preview.dataAsOf, evidenceId: "ATR14-1D" };
  } catch {
    return { status: "unavailable" };
  }
}
