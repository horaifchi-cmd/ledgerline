"use client";

import { useEffect, useRef, useState } from "react";

import { formatPrice } from "@/lib/format";
import type { Bar, Level } from "@/lib/analysis";
import { COPY } from "@/lib/copy";
import { COMPACT_WIDTH } from "@/lib/chart-window.mjs";

const WIDE = { width: 760, height: 360 };
const COMPACT_HEIGHT = 330;
const PAD = { top: 14, right: 62, bottom: 26, left: 8 };
const VOLUME_H = 52;
const BODY = 6;

const stamp = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const shortDay = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric" });

export function CandleChart({
  bars,
  symbol,
  levels = [],
  totalBars,
}: {
  bars: Bar[];
  symbol: string;
  levels?: Level[];
  totalBars?: number;
}) {
  const [cursor, setCursor] = useState<number | null>(null);
  const frame = useRef<HTMLDivElement>(null);
  // On a narrow screen, draw at the real width instead of shrinking a wide
  // drawing, so labels keep their size.
  const [narrow, setNarrow] = useState<number | null>(null);
  useEffect(() => {
    const node = frame.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) => {
      const width = Math.floor(entry.contentRect.width);
      setNarrow(width > 0 && width < COMPACT_WIDTH ? Math.max(280, width) : null);
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  const W = narrow ?? WIDE.width;
  const H = narrow ? COMPACT_HEIGHT : WIDE.height;
  const textSize = narrow ? 10.5 : 9;
  const ticks = narrow ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1];
  if (bars.length === 0) {
    return (
      <p className="chart-empty" role="status">
        No bars are stored for this window. Nothing was estimated.
      </p>
    );
  }

  const plotW = W - PAD.left - PAD.right;
  const priceH = H - PAD.top - PAD.bottom - VOLUME_H - 10;
  const slot = plotW / bars.length;
  const body = Math.max(1.8, Math.min(BODY, slot * 0.62));

  const rawHigh = Math.max(...bars.map((b) => b.h));
  const rawLow = Math.min(...bars.map((b) => b.l));
  const padY = (rawHigh - rawLow) * 0.06 || rawHigh * 0.02;
  const high = rawHigh + padY;
  const low = rawLow - padY;
  const maxVolume = Math.max(...bars.map((b) => b.v), 1);

  const y = (value: number) => PAD.top + ((high - value) / (high - low)) * priceH;
  const x = (index: number) => PAD.left + index * slot + slot / 2;
  const volumeTop = PAD.top + priceH + 10;
  const volY = (v: number) => volumeTop + VOLUME_H - (v / maxVolume) * VOLUME_H;

  const gridCount = 5;
  const grid = Array.from({ length: gridCount + 1 }, (_, i) =>
    low + ((high - low) * i) / gridCount,
  );

  const closes = bars.map((b) => b.c);
  const sma = (period: number) =>
    closes.map((_, i) => {
      if (i < period - 1) return null;
      const slice = closes.slice(i - period + 1, i + 1);
      return slice.reduce((sum, value) => sum + value, 0) / period;
    });

  const sma20 = sma(20);
  const sma50 = sma(50);

  const pathFor = (values: Array<number | null>) => {
    const parts: string[] = [];
    values.forEach((value, i) => {
      if (value === null) return;
      parts.push((parts.length === 0 ? "M" : "L") + x(i).toFixed(1) + " " + y(value).toFixed(1));
    });
    return parts.join(" ");
  };

  const last = bars[bars.length - 1];
  const first = bars[0];
  const changePct = ((last.c - first.c) / first.c) * 100;
  const active = cursor === null ? bars.length - 1 : cursor;
  const shown = bars[active];
  const total = totalBars ?? bars.length;
  const label =
    symbol +
    " " +
    total +
    " demo candles. Window shows " +
    bars.length +
    " bars from " +
    formatPrice(first.c) +
    " to " +
    formatPrice(last.c) +
    ", " +
    changePct.toFixed(1) +
    " percent. Not market data.";

  const handleMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    if (rect.width === 0) return;
    const svgX = ((event.clientX - rect.left) / rect.width) * W;
    const index = Math.floor((svgX - PAD.left) / slot);
    setCursor(Math.max(0, Math.min(bars.length - 1, index)));
  };

  return (
    <div className="chart-canvas" ref={frame}>
      <div className="chart-readout mono">
        <span>{stamp.format(new Date(shown.t))}</span>
        <span>O {formatPrice(shown.o)}</span>
        <span>H {formatPrice(shown.h)}</span>
        <span>L {formatPrice(shown.l)}</span>
        <span>C {formatPrice(shown.c)}</span>
        <span>V {(shown.v / 1e6).toFixed(2)}M</span>
      </div>
      <svg
        viewBox={"0 0 " + W + " " + H}
        role="img"
        aria-label={label}
        onPointerMove={handleMove}
        onPointerLeave={() => setCursor(null)}
        style={{ touchAction: "pan-y" }}
      >
        {grid.map((value, i) => (
          <g key={i}>
            <line
              x1={PAD.left}
              x2={W - PAD.right}
              y1={y(value)}
              y2={y(value)}
              stroke="rgba(38,51,68,0.85)"
              strokeWidth={1}
              strokeDasharray={i === 0 ? undefined : "2 4"}
            />
            <text
              x={W - PAD.right + 8}
              y={y(value) + 3.5}
              fill="#7D8A9B"
              fontSize={textSize}
              fontFamily="var(--font-mono)"
            >
              {value.toFixed(2)}
            </text>
          </g>
        ))}

        {levels.map((level) => {
          if (level.price < low || level.price > high) return null;
          const resistance = level.role === "Resistance";
          return (
            <g key={level.id}>
              <line
                x1={PAD.left}
                x2={W - PAD.right}
                y1={y(level.price)}
                y2={y(level.price)}
                stroke={resistance ? "#E0B07A" : "#7FCFB0"}
                strokeWidth={1}
                strokeDasharray="5 4"
                opacity={0.65}
              />
            </g>
          );
        })}

        <path d={pathFor(sma20)} fill="none" stroke="#5B8DEF" strokeWidth={1.4} opacity={0.95} />
        <path d={pathFor(sma50)} fill="none" stroke="#B9A6DD" strokeWidth={1.4} opacity={0.9} />

        {bars.map((bar, i) => {
          const up = bar.c >= bar.o;
          const color = up ? "#7FCFB0" : "#E08A8A";
          const top = y(Math.max(bar.o, bar.c));
          const bottom = y(Math.min(bar.o, bar.c));
          const height = Math.max(1.4, bottom - top);
          return (
            <g key={bar.t}>
              <line
                x1={x(i)}
                x2={x(i)}
                y1={y(bar.h)}
                y2={y(bar.l)}
                stroke={color}
                strokeWidth={1}
                opacity={0.75}
              />
              <rect
                x={x(i) - body / 2}
                y={top}
                width={body}
                height={height}
                fill={up ? "rgba(11,16,23,0.9)" : color}
                fillOpacity={up ? 1 : 0.85}
                stroke={color}
                strokeWidth={1}
                rx={0.6}
              />
              <rect
                x={x(i) - body / 2}
                y={volY(bar.v)}
                width={body}
                height={volumeTop + VOLUME_H - volY(bar.v)}
                fill={color}
                opacity={0.22}
                rx={0.6}
              />
            </g>
          );
        })}

        {/* Labels are drawn over the candles so they stay readable. */}
        {levels.map((level) => {
          if (level.price < low || level.price > high) return null;
          const resistance = level.role === "Resistance";
          return (
            <g key={`label-${level.id}`} pointerEvents="none">
              <text
                paintOrder="stroke"
                stroke="#0B1017"
                strokeWidth={3}
                x={PAD.left + 3}
                y={y(level.price) - 3}
                fill={resistance ? "#E0B07A" : "#7FCFB0"}
                fontSize={8.5}
                fontFamily="var(--font-mono)"
              >
                {(resistance ? "R " : "S ") + formatPrice(level.price)}
              </text>
            </g>
          );
        })}

        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={y(last.c)}
          y2={y(last.c)}
          stroke="#8AB4F8"
          strokeWidth={1}
          strokeDasharray="3 3"
          opacity={0.5}
        />
        <rect x={W - PAD.right + 3} y={y(last.c) - 8} width={56} height={16} rx={2} fill="#5B8DEF" />
        <text
          x={W - PAD.right + 31}
          y={y(last.c) + 3.5}
          fill="#0B1017"
          fontSize={textSize}
          fontWeight={600}
          textAnchor="middle"
          fontFamily="var(--font-mono)"
        >
          {last.c.toFixed(2)}
        </text>

        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={volumeTop + VOLUME_H}
          y2={volumeTop + VOLUME_H}
          stroke="rgba(38,51,68,0.9)"
        />

        {cursor !== null ? (
          <g pointerEvents="none">
            <line
              x1={x(cursor)}
              x2={x(cursor)}
              y1={PAD.top}
              y2={volumeTop + VOLUME_H}
              stroke="#8AB4F8"
              strokeWidth={1}
              strokeDasharray="3 3"
              opacity={0.7}
            />
            <line
              x1={PAD.left}
              x2={W - PAD.right}
              y1={y(bars[cursor].c)}
              y2={y(bars[cursor].c)}
              stroke="#8AB4F8"
              strokeWidth={1}
              strokeDasharray="3 3"
              opacity={0.55}
            />
            <circle cx={x(cursor)} cy={y(bars[cursor].c)} r={2.4} fill="#8AB4F8" />
          </g>
        ) : null}

        {ticks.map((fraction) => {
          const index = Math.round((bars.length - 1) * fraction);
          return (
            <text
              key={fraction}
              x={x(index)}
              y={H - 6}
              fill="#7D8A9B"
              fontSize={textSize}
              fontFamily="var(--font-mono)"
              textAnchor={fraction === 0 ? "start" : fraction === 1 ? "end" : "middle"}
            >
              {(narrow ? shortDay : stamp).format(new Date(bars[index].t))}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

export function ChartLegend() {
  return (
    <span
      className="mono chart-legend"
      style={{
        fontSize: 9,
        letterSpacing: "0.06em",
        textTransform: "uppercase",
        display: "flex",
        gap: 14,
        flexWrap: "wrap",
      }}
    >
      <span style={{ color: "#8AB4F8" }}>— SMA 20</span>
      <span style={{ color: "#B9A6DD" }}>– – SMA 50</span>
      <span style={{ color: "#E0B07A" }}>– – resistance</span>
      <span style={{ color: "#7FCFB0" }}>– – support</span>
      <span style={{ color: "var(--faint)" }}>volume</span>
    </span>
  );
}

export function BarsTable({ bars, totalBars }: { bars: Bar[]; totalBars?: number }) {
  const rows = bars.slice().reverse();
  return (
    <div className="bars-table">
      <table>
        <caption className="visually-hidden">
          {rows.length} of {totalBars ?? bars.length} visible OHLCV bars, most recent first.
          {COPY.data.tableCaption}
        </caption>
        <thead>
          <tr>
            <th scope="col">Time</th>
            <th scope="col">Open</th>
            <th scope="col">High</th>
            <th scope="col">Low</th>
            <th scope="col">Close</th>
            <th scope="col">Volume</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((bar) => (
            <tr key={bar.t}>
              <td>{stamp.format(new Date(bar.t))}</td>
              <td>{bar.o.toFixed(2)}</td>
              <td>{bar.h.toFixed(2)}</td>
              <td>{bar.l.toFixed(2)}</td>
              <td>{bar.c.toFixed(2)}</td>
              <td>{(bar.v / 1e6).toFixed(2)}M</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
