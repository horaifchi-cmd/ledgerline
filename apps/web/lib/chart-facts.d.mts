import type { BarFreshness, BarPoint, BarProvenance, BarsResponse, Timeframe } from "./types";

export type Bar = BarPoint;
export type Pivot = { index: number; type: "high" | "low"; price: number; t: string };
export type Level = { id: string; price: number; role: "Resistance" | "Support"; sources: string[]; touches: number; strength: number; distancePct: number };
export type Scenario = { id: string; title: string; bias: string; trigger: string; confirmation: string; invalidation: string; evidenceIds: string[] };
export type Facts = {
  timeframe: string;
  trend: { label: string; checks: string[]; passed: boolean[] };
  regime: { label: string | null; detail: string };
  rsi: number;
  rsiLabel: string;
  atr: number;
  atrPct: number;
  atrPercentile: number | null;
  relVolume: number | null;
  range: { bars: number; high: number; low: number };
  structure: { label: string; note: string; pivots: Pivot[] };
  levels: Level[];
  scenarios: Scenario[];
  evidence: string[];
};
export type Frame = {
  id: Timeframe;
  label: string;
  bars: Bar[];
  facts: Facts | null;
  ema20: (number | null)[];
  ema50: (number | null)[];
  status: "ok" | "insufficient_history";
  required: number;
  provenance: BarProvenance;
  freshness: BarFreshness;
};
export type ChartContext = { frames: Record<string, unknown> };
export const TIMEFRAME_LABELS: Record<Timeframe, string>;
export const TREND_CHECKS: string[];
export function chartFacts(timeframe: string, context: unknown): Facts | null;
export function framesFrom(responses: BarsResponse[], context: ChartContext | null): Frame[];
