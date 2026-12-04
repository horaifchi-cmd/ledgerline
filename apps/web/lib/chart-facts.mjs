/**
 * Reshapes the engine's output for the chart page. It renames and picks fields;
 * it never calculates a reading, so the chart cannot disagree with a report.
 */
export const TIMEFRAME_LABELS = { "1D": "Daily", "4H": "4 hours", "1H": "1 hour", "30m": "30 min", "15m": "15 min" };

/** The engine's four trend votes, in the order it casts them. */
export const TREND_CHECKS = ["Close above EMA 20", "EMA 20 above EMA 50", "EMA 20 rising over five bars", "Close above EMA 50"];

const words = (text) => {
  const clean = String(text ?? "").replaceAll("_", " ");
  return clean.charAt(0).toUpperCase() + clean.slice(1);
};

export function chartFacts(timeframe, context) {
  if (!context || context.status !== "ok") return null;
  const { facts, regime, scenarios, evidenceIds } = context;
  return {
    timeframe,
    trend: { label: words(facts.trend.label), checks: TREND_CHECKS, passed: facts.trend.votes },
    regime: { label: regime.status === "ok" ? words(regime.label) : null, detail: regime.note ?? "" },
    rsi: facts.momentum.rsi14,
    rsiLabel: facts.momentum.rsiLabel,
    atr: facts.volatility.atr14,
    atrPct: facts.volatility.atrPct,
    atrPercentile: facts.volatility.atrPercentile,
    relVolume: facts.volume.relative,
    range: { bars: facts.range.windowBars, high: facts.range.high, low: facts.range.low },
    structure: { label: facts.structure.label, note: facts.structure.note, pivots: facts.structure.pivots },
    levels: facts.levels,
    scenarios,
    evidence: evidenceIds,
  };
}

export function framesFrom(responses, context) {
  return responses.map((response) => {
    const frame = context?.frames?.[response.timeframe];
    return {
      id: response.timeframe,
      label: TIMEFRAME_LABELS[response.timeframe],
      bars: response.bars,
      facts: chartFacts(response.timeframe, frame),
      ema20: frame?.ema20 ?? [],
      ema50: frame?.ema50 ?? [],
      status: response.status,
      required: response.required,
      provenance: response.provenance,
      freshness: response.freshness,
    };
  });
}
