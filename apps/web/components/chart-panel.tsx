"use client";

import { useActionState, useEffect, useMemo, useState } from "react";

import { generateAnalysisAction, type GenerateState } from "@/app/actions";
import { BarsTable, CandleChart, ChartLegend } from "@/components/candle-chart";
import type { Frame } from "@/lib/chart-facts.mjs";
import type { Depth, Timeframe } from "@/lib/types";
import {
  COMPACT_WIDTH,
  COMPACT_WINDOW,
  DEFAULT_WINDOW,
  MIN_WINDOW,
  panWindow,
  windowBounds,
  zoomWindow,
} from "@/lib/chart-window.mjs";
import { formatTimestamp } from "@/lib/format";
import { COPY, sourceLabel } from "@/lib/copy";

export function ChartPanel({ frames, symbol }: { frames: Frame[]; symbol: string }) {
  const [tf, setTf] = useState<string>(frames[0]?.id ?? "1D");
  const [windowSize, setWindowSize] = useState(DEFAULT_WINDOW);
  const [start, setStart] = useState(() => {
    const total = frames[0]?.bars.length ?? 0;
    return Math.max(0, total - Math.min(DEFAULT_WINDOW, total));
  });
  const [showTable, setShowTable] = useState(false);
  const [defaultWindow, setDefaultWindow] = useState(DEFAULT_WINDOW);

  useEffect(() => {
    if (!window.matchMedia(`(max-width: ${COMPACT_WIDTH}px)`).matches) return;
    const total = frames[0]?.bars.length ?? 0;
    setDefaultWindow(COMPACT_WINDOW);
    setWindowSize(COMPACT_WINDOW);
    setStart(Math.max(0, total - Math.min(COMPACT_WINDOW, total)));
    // Once, on arrival: later zooming and panning are the reader's.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const frame = frames.find((f) => f.id === tf) ?? frames[0];
  const bars = frame?.bars ?? [];
  const {
    size,
    start: safeStart,
    maxStart,
  } = windowBounds(start, windowSize, bars.length);
  const visible = useMemo(
    () => bars.slice(safeStart, safeStart + size),
    [bars, safeStart, size],
  );

  if (!frame || visible.length === 0) {
    return (
      <section className="card chart-card" aria-labelledby="chart-heading">
        <div className="card-head">
          <h2 id="chart-heading">Price structure</h2>
          <span className="badge warn">Unavailable</span>
        </div>
        <p className="chart-empty" role="status">
          No stored bars are available for this timeframe. Nothing was estimated.
        </p>
      </section>
    );
  }

  const first = visible[0];
  const last = visible[visible.length - 1];
  const periodChange = ((last.c - first.c) / first.c) * 100;
  const rangeHigh = Math.max(...visible.map((b) => b.h));
  const rangeLow = Math.min(...visible.map((b) => b.l));
  const levels = frame.facts?.levels ?? [];

  const zoom = (direction: 1 | -1) => {
    const next = zoomWindow({
      start: safeStart,
      size,
      total: bars.length,
      direction: direction === 1 ? "in" : "out",
    });
    if (next.size === size && next.start === safeStart) return;
    setWindowSize(next.size);
    setStart(next.start);
  };

  const pan = (direction: 1 | -1) => {
    const next = panWindow({
      start: safeStart,
      size,
      total: bars.length,
      direction,
    });
    setStart(next.start);
  };

  const reset = () => {
    setWindowSize(defaultWindow);
    setStart(Math.max(0, bars.length - Math.min(defaultWindow, bars.length)));
  };

  return (
    <section className="card chart-card" aria-labelledby="chart-heading">
      <div className="card-head">
        <h2 id="chart-heading">Price structure</h2>
        <span className="badge warn">Demo</span>
        <span className="badge">Delayed</span>
        {frame.status === "insufficient_history" ? (
          <span className="badge warn">Insufficient history</span>
        ) : null}
        <span className="badge">Price bars</span>
        <div className="grow" />
        <ChartLegend />
      </div>

      <div className="chart-toolbar">
        <div className="tf-tabs" role="group" aria-label="Timeframe">
          {frames.map((option) => (
            <button
              key={option.id}
              type="button"
              className="tf"
              aria-pressed={frame.id === option.id}
              onClick={() => setTf(option.id)}
            >
              {option.label}
            </button>
          ))}
        </div>
        <div className="grow" />
        <div className="chart-window" role="group" aria-label="Chart window">
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => pan(-1)}
            disabled={safeStart === 0}
            aria-label="Pan chart left"
          >
            ←
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => pan(1)}
            disabled={safeStart >= maxStart}
            aria-label="Pan chart right"
          >
            →
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => zoom(1)}
            disabled={size <= MIN_WINDOW}
            aria-label="Zoom in"
          >
            +
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => zoom(-1)}
            disabled={size >= bars.length}
            aria-label="Zoom out"
          >
            −
          </button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={reset}>
            Reset
          </button>
        </div>
        <button
          type="button"
          className="btn btn-ghost btn-sm table-toggle"
          aria-pressed={showTable}
          onClick={() => setShowTable((value) => !value)}
        >
          {showTable ? "Hide" : "Show"} data table
        </button>
      </div>

      <p className="chart-window-label mono">
        {safeStart + 1}–{safeStart + visible.length} of {bars.length} stored bars
      </p>

      {frame.status === "insufficient_history" ? (
        <p className="chart-insufficient" role="status">Only {bars.length} of the {frame.required} bars needed are stored. {COPY.chart.tooShort}</p>
      ) : null}

      {showTable ? (
        <BarsTable bars={visible} totalBars={bars.length} />
      ) : (
        <div className="chart-wrap">
          <CandleChart
          ema20={frame.ema20.slice(safeStart, safeStart + size)}
          ema50={frame.ema50.slice(safeStart, safeStart + size)}
            bars={visible}
            symbol={symbol}
            levels={levels}
            totalBars={bars.length}
          />
        </div>
      )}

      <div className="chart-note">
        <span>
          <b>{visible.length}</b> of <b>{bars.length}</b> demo candles · <b>{frame.id}</b>
        </span>
        <span>
          Window range <b>{rangeLow.toFixed(2)} – {rangeHigh.toFixed(2)}</b>
        </span>
        <span>
          Window change{" "}
          <b className={periodChange >= 0 ? "up" : "down"}>
            {periodChange >= 0 ? "+" : ""}
            {periodChange.toFixed(2)}%
          </b>
        </span>
      </div>

      <div className="chart-provenance">
        <span>
          <b>{frame.provenance.label}</b> · source {sourceLabel(frame.provenance.source)}
        </span>
        <span>Adjusted {frame.provenance.adjusted ? "yes" : "no"}</span>
        <span>Delayed · not licensed</span>
        <span>
          As of {formatTimestamp(frame.provenance.asOf)}
          {frame.provenance.ingestedAt
            ? " · ingested " + formatTimestamp(frame.provenance.ingestedAt)
            : ""}
        </span>
      </div>

      <p className="chart-summary">
        <b>What this shows.</b> {COPY.chart.summary} {COPY.data.footnote}
      </p>
    </section>
  );
}

const DEPTH_COST: Record<string, number> = { basic: 1, deep: 3, advanced: 8 };
const INITIAL_GENERATE_STATE: GenerateState = { status: "idle", message: "" };

export function GenerateButton({
  symbol,
  defaultTimeframe,
  defaultDepth,
  timeframes,
  depths,
}: {
  symbol: string;
  defaultTimeframe: Timeframe;
  defaultDepth: Depth;
  timeframes: Timeframe[];
  depths: Depth[];
}) {
  const [state, formAction, pending] = useActionState(generateAnalysisAction, INITIAL_GENERATE_STATE);
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [timeframe, setTimeframe] = useState<Timeframe>(
    timeframes.includes(defaultTimeframe) ? defaultTimeframe : timeframes[0] ?? "1D",
  );
  const [depth, setDepth] = useState<Depth>(
    depths.includes(defaultDepth) ? defaultDepth : depths[0] ?? "basic",
  );

  useEffect(() => {
    setIdempotencyKey(crypto.randomUUID());
  }, []);

  const cost = DEPTH_COST[depth] ?? 1;

  return (
    <form action={formAction} className="generate-form" aria-label={`Generate analysis for ${symbol}`}>
      <input type="hidden" name="symbol" value={symbol} />
      <input type="hidden" name="idempotencyKey" value={idempotencyKey} />
      <label className="generate-field">
        <span>{COPY.generate.timeframe}</span>
        <select name="timeframe" value={timeframe} onChange={(event) => setTimeframe(event.target.value as Timeframe)}>
          {timeframes.map((item) => <option key={item} value={item}>{COPY.generate.timeframes[item] ?? item}</option>)}
        </select>
      </label>
      <label className="generate-field">
        <span>{COPY.generate.depth}</span>
        <select name="depth" value={depth} onChange={(event) => setDepth(event.target.value as Depth)}>
          {depths.map((item) => <option key={item} value={item}>{COPY.generate.depths[item] ?? item}</option>)}
        </select>
      </label>
      <button type="submit" className="btn btn-primary generate-submit" disabled={pending || !idempotencyKey}>
        {pending ? COPY.chart.generating : `${COPY.generate.button} · ${cost} ${cost === 1 ? "credit" : "credits"}`}
      </button>
      <p className="generate-note">{COPY.generate.note}</p>
      {state.status === "error" ? <p className="field-error generate-error" role="alert">{state.message}</p> : null}
    </form>
  );
}
