import type {
  BarFreshness,
  BarPoint,
  BarProvenance,
  BarsResponse,
  Timeframe,
} from "./types";

export type Bar = BarPoint;
export const TIMEFRAME_LABELS: Record<Timeframe, string> = {
  "1D": "Daily",
  "4H": "4 hours",
  "1H": "1 hour",
  "30m": "30 min",
  "15m": "15 min",
};
export type Pivot = { index: number; type: "high" | "low"; price: number; t: string };
export type Level = {
  id: string;
  price: number;
  role: "Resistance" | "Support";
  sources: string[];
  touches: number;
  strength: number;
  distancePct: number;
  evidence: string;
};
export type Scenario = {
  title: string;
  bias: "Constructive" | "Cautious" | "Neutral";
  trigger: string;
  confirmation: string;
  invalidation: string;
  evidence: string[];
};
export type Facts = {
  timeframe: string;
  last: number;
  prevClose: number;
  changePct: number;
  ema20: number;
  ema50: number;
  emaSlopePct: number;
  rsi: number;
  rsiLabel: string;
  atr: number;
  atrPct: number;
  atrPercentile: number;
  volatility: string;
  relVolume: number;
  volumeAvg20: number;
  high20: number;
  low20: number;
  regime: { label: string; score: number; checks: string[]; passed: boolean[]; agreement: string };
  structure: { label: string; pivots: Pivot[]; note: string };
  levels: Level[];
  scenarios: Scenario[];
  evidence: string[];
};
export type Frame = {
  id: Timeframe;
  label: string;
  bars: Bar[];
  facts: Facts | null;
  status: "ok" | "insufficient_history";
  required: number;
  provenance: BarProvenance;
  freshness: BarFreshness;
};

const round = (value: number, places = 2) => Number(value.toFixed(places));
const pct = (a: number, b: number) => (b === 0 ? 0 : ((a - b) / b) * 100);

function emaSeries(values: number[], period: number): number[] {
  const out: number[] = [];
  const multiplier = 2 / (period + 1);
  values.forEach((value, i) => {
    out.push(i === 0 ? value : value * multiplier + out[i - 1] * (1 - multiplier));
  });
  return out;
}

function rsiLast(values: number[], period = 14): number {
  if (values.length <= period) return 50;
  let gains = 0;
  let losses = 0;
  for (let i = 1; i <= period; i += 1) {
    const delta = values[i] - values[i - 1];
    if (delta >= 0) gains += delta;
    else losses -= delta;
  }
  let avgGain = gains / period;
  let avgLoss = losses / period;
  for (let i = period + 1; i < values.length; i += 1) {
    const delta = values[i] - values[i - 1];
    avgGain = (avgGain * (period - 1) + Math.max(delta, 0)) / period;
    avgLoss = (avgLoss * (period - 1) + Math.max(-delta, 0)) / period;
  }
  if (avgLoss === 0) return 100;
  return 100 - 100 / (1 + avgGain / avgLoss);
}

function atrSeries(bars: Bar[], period = 14): number[] {
  const trs = bars.map((bar, i) => {
    if (i === 0) return bar.h - bar.l;
    const prev = bars[i - 1].c;
    return Math.max(bar.h - bar.l, Math.abs(bar.h - prev), Math.abs(bar.l - prev));
  });
  const out: number[] = [];
  let current = trs.slice(0, period).reduce((sum, v) => sum + v, 0) / period;
  trs.forEach((tr, i) => {
    if (i < period) {
      out.push(i === period - 1 ? current : tr);
    } else {
      current = (current * (period - 1) + tr) / period;
      out.push(current);
    }
  });
  return out;
}

function percentileRank(values: number[], value: number): number {
  const window = values.slice(-60);
  if (window.length === 0) return 0;
  const below = window.filter((v) => v <= value).length;
  return (below / window.length) * 100;
}

function pivots(bars: Bar[], k = 2): Pivot[] {
  const out: Pivot[] = [];
  for (let i = k; i < bars.length - k; i += 1) {
    const window = bars.slice(i - k, i + k + 1);
    const height = Math.max(...window.map((b) => b.h));
    const depth = Math.min(...window.map((b) => b.l));
    if (bars[i].h >= height) out.push({ index: i, type: "high", price: bars[i].h, t: bars[i].t });
    if (bars[i].l <= depth) out.push({ index: i, type: "low", price: bars[i].l, t: bars[i].t });
  }
  return out.slice(-8);
}

function structureFor(points: Pivot[]): { label: string; note: string; pivots: Pivot[] } {
  const recent = points.slice(-4);
  const highs = recent.filter((p) => p.type === "high").slice(-2);
  const lows = recent.filter((p) => p.type === "low").slice(-2);
  if (highs.length < 2 || lows.length < 2) {
    return { label: "Unresolved", note: "Not enough confirmed pivots in this window.", pivots: recent };
  }
  const higherHigh = highs[1].price > highs[0].price;
  const higherLow = lows[1].price > lows[0].price;
  if (higherHigh && higherLow) {
    return {
      label: "Higher highs, higher lows",
      note: "Both the last swing high and the last swing low advanced.",
      pivots: recent,
    };
  }
  if (!higherHigh && !higherLow) {
    return {
      label: "Lower highs, lower lows",
      note: "Both the last swing high and the last swing low stepped down.",
      pivots: recent,
    };
  }
  if (higherHigh && !higherLow) {
    return {
      label: "Expanding range",
      note: "Highs advanced while lows stepped back: range expansion, not a clean trend.",
      pivots: recent,
    };
  }
  return {
    label: "Contracting range",
    note: "Highs stepped back while lows advanced: compression inside a narrowing range.",
    pivots: recent,
  };
}

function buildLevels(bars: Bar[], factsBase: { last: number; atr: number; ema20: number; ema50: number }): Level[] {
  const { last, atr, ema20, ema50 } = factsBase;
  const n = bars.length;
  const highs = bars.map((b) => b.h);
  const lows = bars.map((b) => b.l);
  const candidates: Array<{ price: number; source: string }> = [
    { price: Math.max(...highs.slice(-20)), source: "20-bar high" },
    { price: Math.min(...lows.slice(-20)), source: "20-bar low" },
    { price: Math.max(...highs.slice(-50)), source: "50-bar high" },
    { price: Math.min(...lows.slice(-50)), source: "50-bar low" },
    { price: bars[n - 2].h, source: "Prior bar high" },
    { price: bars[n - 2].l, source: "Prior bar low" },
    { price: ema20, source: "EMA 20" },
    { price: ema50, source: "EMA 50" },
  ];
  const p = pivots(bars);
  const lastHigh = p.filter((x) => x.type === "high").slice(-2);
  const lastLow = p.filter((x) => x.type === "low").slice(-2);
  lastHigh.forEach((x) => candidates.push({ price: x.price, source: "Swing high" }));
  lastLow.forEach((x) => candidates.push({ price: x.price, source: "Swing low" }));

  const clusters: Array<{ prices: number[]; sources: Set<string> }> = [];
  candidates.sort((a, b) => a.price - b.price);
  for (const candidate of candidates) {
    const cluster = clusters[clusters.length - 1];
    if (cluster && Math.abs(candidate.price - cluster.prices[0]) <= atr * 0.35) {
      cluster.prices.push(candidate.price);
      cluster.sources.add(candidate.source);
    } else {
      clusters.push({ prices: [candidate.price], sources: new Set([candidate.source]) });
    }
  }

  const all = clusters.map((cluster) => {
    const price = cluster.prices.reduce((sum, v) => sum + v, 0) / cluster.prices.length;
    const touches = bars.slice(-60).filter((b) => b.h >= price - atr * 0.2 && b.l <= price + atr * 0.2).length;
    const strength = Math.min(4, (cluster.sources.size >= 2 ? 2 : 1) + (touches >= 3 ? 2 : touches >= 1 ? 1 : 0));
    return {
      price: round(price),
      role: price >= last ? ("Resistance" as const) : ("Support" as const),
      sources: Array.from(cluster.sources).sort(),
      touches,
      strength,
      distancePct: round(pct(price, last)),
    };
  });

  const near = all.filter((level) => Math.abs(level.distancePct) <= 12);
  const pool = near.length >= 3 ? near : all;
  const selected = pool
    .sort((a, b) => Math.abs(a.distancePct) - Math.abs(b.distancePct))
    .slice(0, 4);

  return selected
    .sort((a, b) => b.price - a.price)
    .map((level, index) => ({
      ...level,
      id: `LVL-${index + 1}`,
      evidence: `LVL-${index + 1}`,
    }));
}

export function buildFacts(symbol: string, timeframe: string, bars: Bar[], avgVolume: number): Facts {
  const closes = bars.map((b) => b.c);
  const last = closes[closes.length - 1];
  const prevClose = closes[closes.length - 2];
  const ema20s = emaSeries(closes, 20);
  const ema50s = emaSeries(closes, 50);
  const ema20 = ema20s[ema20s.length - 1];
  const ema50 = ema50s[ema50s.length - 1];
  const atrs = atrSeries(bars);
  const atr = atrs[atrs.length - 1];
  const atrPct = (atr / last) * 100;
  const atrPercentile = percentileRank(atrs, atr);
  const rsi = rsiLast(closes);

  const volumeAvg20 = bars.slice(-21, -1).reduce((sum, b) => sum + b.v, 0) / 20;
  const relVolume = bars[bars.length - 1].v / volumeAvg20;
  const slope = ((ema20s[ema20s.length - 1] - ema20s[ema20s.length - 6]) / atr) * 100;

  const votes = [
    { name: "Close above EMA 20", pass: last > ema20 },
    { name: "EMA 20 above EMA 50", pass: ema20 > ema50 },
    { name: "EMA 20 rising over five bars", pass: slope > 0 },
    { name: "Close above EMA 50", pass: last > ema50 },
  ];
  const score = votes.filter((v) => v.pass).length;

  let regime = score >= 3 ? "Uptrend" : score <= 1 ? "Downtrend" : "Range";
  if (atrPercentile <= 20) regime = "Compression";

  const structure = structureFor(pivots(bars));
  const levels = buildLevels(bars, { last, atr, ema20, ema50 });

  const resistance = levels.filter((l) => l.role === "Resistance").sort((a, b) => a.price - b.price)[0];
  const support = levels.filter((l) => l.role === "Support").sort((a, b) => b.price - a.price)[0];
  const r = resistance?.price ?? Math.max(...bars.slice(-20).map((b) => b.h));
  const s = support?.price ?? Math.min(...bars.slice(-20).map((b) => b.l));
  const rId = resistance?.id ?? "LVL-R";
  const sId = support?.id ?? "LVL-S";
  const volThreshold = 1.5;
  const emaId = "EMA-20";

  let scenarios: Scenario[];
  if (regime === "Uptrend" || (regime === "Compression" && score >= 3)) {
    scenarios = [
      {
        title: "Continuation above resistance",
        bias: "Constructive",
        trigger: `A close above ${r.toFixed(2)} on relative volume at or above ${volThreshold.toFixed(1)}×.`,
        confirmation: `The following bar holds a higher low above the 20-period mean at ${ema20.toFixed(2)}.`,
        invalidation: `A close back below ${r.toFixed(2)}, or below support at ${s.toFixed(2)}, whichever comes first.`,
        evidence: [rId, emaId, "VOL-20", "STR-1"],
      },
      {
        title: "Failed push",
        bias: "Cautious",
        trigger: `Price trades above ${r.toFixed(2)} but closes back below it within two bars.`,
        confirmation: `The failed bar is followed by a close under the prior bar low.`,
        invalidation: `A reclaim of ${r.toFixed(2)} on above-median volume.`,
        evidence: [rId, "PX-1D", "VOL-20"],
      },
    ];
  } else if (regime === "Downtrend") {
    scenarios = [
      {
        title: "Breakdown through support",
        bias: "Cautious",
        trigger: `A close below ${s.toFixed(2)} on relative volume at or above ${volThreshold.toFixed(1)}×.`,
        confirmation: `A retest of ${s.toFixed(2)} from below fails to close back above it.`,
        invalidation: `A close back above ${s.toFixed(2)} and then above the 20-period mean at ${ema20.toFixed(2)}.`,
        evidence: [sId, emaId, "VOL-20", "STR-1"],
      },
      {
        title: "Reclaim attempt",
        bias: "Neutral",
        trigger: `A close above the 20-period mean at ${ema20.toFixed(2)}.`,
        confirmation: `Two consecutive closes above the mean with a higher low.`,
        invalidation: `A close back below ${s.toFixed(2)}.`,
        evidence: [emaId, sId, "STR-1"],
      },
    ];
  } else {
    scenarios = [
      {
        title: "Range resolution",
        bias: "Neutral",
        trigger: `A close outside ${s.toFixed(2)} – ${r.toFixed(2)} on relative volume at or above ${volThreshold.toFixed(1)}×.`,
        confirmation: `A retest of the broken boundary that holds on a closing basis.`,
        invalidation: `A close back inside the range within three bars.`,
        evidence: [sId, rId, "VOL-20", "ATR-14"],
      },
      {
        title: "Boundary rejection",
        bias: "Neutral",
        trigger: `A test of ${r.toFixed(2)} or ${s.toFixed(2)} that closes back inside the range.`,
        confirmation: `The rejection bar is followed by a close beyond the range midpoint.`,
        invalidation: `A close outside the range on expanding volume.`,
        evidence: [rId, sId, "ATR-14"],
      },
    ];
  }

  const rsiLabel =
    rsi >= 70 ? "Overbought" : rsi <= 30 ? "Oversold" : rsi >= 55 ? "Firm" : rsi <= 45 ? "Soft" : "Neutral";
  const volatility = atrPct < 1 ? "Low" : atrPct < 2 ? "Normal" : atrPct < 3.5 ? "Elevated" : "High";
  const evidence = [
    `PX-${timeframe}`,
    "EMA-20",
    "EMA-50",
    "RSI-14",
    "ATR-14",
    "VOL-20",
    "STR-1",
    ...levels.map((l) => l.evidence),
  ];

  return {
    timeframe,
    last: round(last),
    prevClose: round(prevClose),
    changePct: round(pct(last, prevClose)),
    ema20: round(ema20),
    ema50: round(ema50),
    emaSlopePct: round(slope),
    rsi: round(rsi, 1),
    rsiLabel,
    atr: round(atr),
    atrPct: round(atrPct),
    atrPercentile: Math.round(atrPercentile),
    volatility,
    relVolume: round(relVolume, 2),
    volumeAvg20: Math.round(volumeAvg20),
    high20: round(Math.max(...bars.slice(-20).map((b) => b.h))),
    low20: round(Math.min(...bars.slice(-20).map((b) => b.l))),
    regime: {
      label: regime,
      score,
      checks: votes.map((v) => v.name),
      passed: votes.map((v) => v.pass),
      agreement: `${score} of 4 checks`,
    },
    structure: {
      label: structure.label,
      note: structure.note,
      pivots: structure.pivots.map((p) => ({ ...p, price: round(p.price) })),
    },
    levels,
    scenarios,
    evidence,
  };
}

export function framesFromBars(responses: BarsResponse[]): Frame[] {
  return responses.map((response) => {
    const bars = response.bars;
    return {
      id: response.timeframe,
      label: TIMEFRAME_LABELS[response.timeframe],
      bars,
      facts:
        response.status === "ok" ? buildFacts(response.symbol, response.timeframe, bars, 0) : null,
      status: response.status,
      required: response.required,
      provenance: response.provenance,
      freshness: response.freshness,
    };
  });
}