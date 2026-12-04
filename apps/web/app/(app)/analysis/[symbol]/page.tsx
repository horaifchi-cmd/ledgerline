import Link from "next/link";
import { notFound } from "next/navigation";

import {
  ApiError,
  getBars,
  getInstrument,
  getMe,
  getMeta,
  getWatchlist,
  userMessage,
} from "@/lib/api";
import { framesFromBars } from "@/lib/analysis";
import { ANALYSIS_TIMEFRAMES } from "@/lib/constants";
import type { BarsResponse, Depth } from "@/lib/types";
import { formatCompact, formatPercent, formatPrice, formatTimestamp, formatVolume } from "@/lib/format";
import { AnalysisContext } from "@/components/analysis-context";
import { ChartPanel, GenerateButton } from "@/components/chart-panel";
import { Badge, Eyebrow } from "@/components/ui";
import { IconArrow, IconChevron, IconInfo } from "@/components/icons";
import { WatchlistToggle } from "@/components/watchlist-controls";

const DEPTH_ORDER: readonly Depth[] = ["basic", "deep", "advanced"];

export async function generateMetadata({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = await params;
  const instrument = await getInstrument(symbol.toUpperCase()).catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  });
  if (!instrument) notFound();
  return { title: instrument.symbol };
}

export default async function AnalysisPage({ params }: { params: Promise<{ symbol: string }> }) {
  const { symbol } = await params;
  const upper = symbol.toUpperCase();

  let instrument;
  try {
    instrument = await getInstrument(upper);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }

  const [me, watchlist, meta, barResults] = await Promise.all([
    getMe(),
    getWatchlist(),
    getMeta(),
    Promise.allSettled(ANALYSIS_TIMEFRAMES.map((timeframe) => getBars(instrument.symbol, timeframe, 300))),
  ]);

  const barResponses = barResults
    .filter((result): result is PromiseFulfilledResult<BarsResponse> => result.status === "fulfilled")
    .map((result) => result.value);
  const barError = barResults.find(
    (result): result is PromiseRejectedResult => result.status === "rejected",
  )?.reason;

  const frames = framesFromBars(barResponses);
  const daily = frames.find((frame) => frame.id === "1D" && frame.facts)?.facts ?? frames.find((frame) => frame.facts)?.facts;
  const inWatchlist = watchlist.items.some((row) => row.symbol === instrument.symbol);
  const hasQuote =
    instrument.dataStatus === "fixture" &&
    instrument.price !== null &&
    instrument.avgVolume !== null;
  const depth = me.profile.defaultDepth;
  const availableTimeframes = ANALYSIS_TIMEFRAMES.filter((item) => me.entitlements.timeframes.includes(item));
  const availableDepths = DEPTH_ORDER.filter((item) =>
    item === "advanced"
      ? me.entitlements.depths.includes("advanced") && me.entitlements.advancedDepth
      : me.entitlements.depths.includes(item),
  );
  const barErrorMessage =
    barError instanceof ApiError
      ? userMessage(barError)
      : "The bar service did not answer. Nothing was estimated.";

  return (
    <>
      <Eyebrow>
        <Link href="/search" className="crumb-link">Universe</Link>
        <IconChevron size={10} />
        {instrument.sector ?? "Unclassified"}
      </Eyebrow>

      <div className="analysis-head">
        <div className="ident">
          <h1 className="sym-title">{instrument.symbol}</h1>
          <div className="sym-name">
            <span>{instrument.name}</span>
            <span aria-hidden="true">·</span>
            <span>{instrument.exchange}</span>
            <Badge>{instrument.type}</Badge>
            {instrument.industry ? <Badge>{instrument.industry}</Badge> : null}
          </div>
        </div>
        <div className="quote">
          <span className="px num">{instrument.price !== null ? formatPrice(instrument.price) : "—"}</span>
          <span
            className={
              "chg num " +
              (instrument.changePct === null ? "muted" : instrument.changePct >= 0 ? "up" : "down")
            }
          >
            {instrument.changePct !== null ? formatPercent(instrument.changePct) : "No quote"}
          </span>
          <span className="quote-meta">
            {instrument.dataStatus === "fixture" ? "synthetic sample · delayed" : "no verified mapping"}
          </span>
        </div>
        <div className="head-actions">
          {hasQuote ? (
            <GenerateButton
              symbol={instrument.symbol}
              defaultTimeframe={me.profile.defaultTimeframe}
              defaultDepth={depth}
              timeframes={availableTimeframes}
              depths={availableDepths}
            />
          ) : null}
          <WatchlistToggle symbol={instrument.symbol} inWatchlist={inWatchlist} />
        </div>
      </div>

      {frames.length === 0 ? (
        <section className="card empty-panel section" aria-labelledby="no-bars">
          <div className="empty">
            <div className="big" id="no-bars">Chart data unavailable.</div>
            <p>
              {barErrorMessage} No bar series is loaded for this instrument in the current
              window, and the workspace will not draw candles or figures it cannot source.
            </p>
            <Link href={`/analysis/${instrument.symbol}`} className="btn btn-sm" style={{ marginTop: 12 }}>
              Retry bars
            </Link>
          </div>
        </section>
      ) : (
        <>
          {frames.length < ANALYSIS_TIMEFRAMES.length ? (
            <p className="chart-insufficient" role="status">
              {frames.length} of {ANALYSIS_TIMEFRAMES.length} timeframes loaded. The missing
              windows are marked unavailable rather than estimated.
            </p>
          ) : null}

          {daily ? (
            <dl className="fact-strip">
              <div><dt>Previous close</dt><dd className="num">{instrument.previousClose !== null ? formatPrice(instrument.previousClose) : "—"}</dd></div>
              <div><dt>Volume (avg)</dt><dd className="num">{formatVolume(instrument.avgVolume!)}</dd></div>
              <div><dt>Market cap</dt><dd className="num">{instrument.marketCap ? formatCompact(instrument.marketCap) : "—"}</dd></div>
              <div><dt>RSI 14</dt><dd className="num">{daily.rsi.toFixed(1)}</dd></div>
              <div><dt>ATR 14</dt><dd className="num">{formatPrice(daily.atr)}</dd></div>
              <div><dt>Rel. volume</dt><dd className="num">{daily.relVolume.toFixed(2)}×</dd></div>
            </dl>
          ) : null}

          <div className="analysis-grid">
            <ChartPanel frames={frames} symbol={instrument.symbol} />
            {daily ? (
              <AnalysisContext facts={daily} price={instrument.price!} sym={instrument.symbol} />
            ) : (
              <aside className="context">
                <section className="card context-card" aria-labelledby="context-unavailable">
                  <div className="card-head">
                    <h2 id="context-unavailable">Analysis context</h2>
                    <span className="badge warn">Pending history</span>
                  </div>
                  <p className="context-copy">
                    At least {frames[0]?.required ?? 260} bars are required before deterministic
                    context can render. Stored history is below that threshold, so no support,
                    resistance, scenario, or evidence card is generated from a shortened window.
                  </p>
                </section>
              </aside>
            )}
          </div>
        </>
      )}

      <footer className="provenance">
        <span><b>Snapshot</b> {formatTimestamp(meta.asOf)}</span>
        <span>
          <b>Bars</b>{" "}
          {frames.length > 0
            ? `${frames.length} timeframes · ${frames[0].bars.length} per window · ${frames[0].provenance.source}`
            : "unavailable"}
        </span>
        <span><b>Evidence</b> {daily?.evidence.length ?? 0} ids</span>
        <span><b>Engine</b> deterministic · {meta?.engineVersion ?? "1.0.0"}</span>
        <span style={{ marginLeft: "auto" }}>
          <Link href="/analyses" className="crumb-link">All analyses <IconArrow size={11} /></Link>
        </span>
      </footer>

      <p className="levels-note" style={{ display: "flex", gap: 7, alignItems: "flex-start" }}>
        <IconInfo size={13} />
        <span>
          Research only. The server engine computes every report fact from stored synthetic
          fixtures. Optional model narration must pass schema, evidence, and number checks;
          with no provider configured it is unavailable and the deterministic sections remain.
          No order can be placed from this workspace, and bars are delayed samples, not licensed or live market data.
        </span>
      </p>
    </>
  );
}
