import Link from "next/link";

import { getAnalyses, getInstruments, getMe, getMeta, getUsage, getWatchlist } from "@/lib/api";
import { formatPercent, formatPrice, formatTimestamp, formatVolume } from "@/lib/format";
import { Badge, Eyebrow } from "@/components/ui";
import { IconArrow, IconChart, IconChevron, IconLock, IconSearch } from "@/components/icons";
import { WatchlistMover, WatchlistToggle } from "@/components/watchlist-controls";
import { COPY } from "@/lib/copy";

const dateLine = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  weekday: "long",
  month: "long",
  day: "numeric",
});

const depthLabel: Record<string, string> = { basic: "Basic", deep: "Deep", advanced: "Advanced" };

export default async function OverviewPage() {
  const [me, usage, watchlist, meta, history, instruments] = await Promise.all([
    getMe(),
    getUsage(),
    getWatchlist(),
    getMeta(),
    getAnalyses(),
    getInstruments(),
  ]);

  const rows = watchlist.items;
  const recent = history.items
    .slice(0, 5)
    .map((run) => ({ run, instrument: instruments.find((row) => row.symbol === run.symbol) ?? null }));
  const symbols = rows.map((row) => row.symbol);
  const pctUsed = usage.creditsTotal > 0 ? (usage.creditsUsed / usage.creditsTotal) * 100 : 0;
  const isEmpty = rows.length === 0;

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Workspace · {dateLine.format(new Date(meta.asOf))}</Eyebrow>
          <h1 className="display">
            The tape, <em>read closely.</em>
          </h1>
          <p className="sub">
            {isEmpty
              ? "Your watchlist is empty. Add a name and the workspace becomes a reading surface: one instrument, one snapshot, one evidence trail."
              : `${rows.length} ${rows.length === 1 ? "instrument" : "instruments"} tracked. ${COPY.home.tracked}`}
          </p>
        </div>
        <div className="head-actions">
          <Link href="/search" className="btn btn-primary">
            {isEmpty ? "Find a name" : "Analyze a name"} <IconArrow size={14} />
          </Link>
          <button type="button" className="btn" disabled title="Screener arrives in phase 2">
            Screen
          </button>
        </div>
      </div>

      <div className="stats">
        <div className="stat">
          <div className="label">Credits remaining</div>
          <div className="value">
            {usage.creditsRemaining} <small>/ {usage.creditsTotal}</small>
          </div>
          <div className="foot">
            {usage.plan} plan · resets{" "}
            {new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(new Date(usage.resetAt))}
          </div>
        </div>
        <div className="stat">
          <div className="label">Watchlist</div>
          <div className="value">
            {rows.length} <small>{rows.length === 1 ? "name" : "names"}</small>
          </div>
          <div className="foot">of {watchlist.limit} on {me.entitlements.plan}</div>
        </div>
        <div className="stat">
          <div className="label">Analyses this month</div>
          <div className="value">
            {usage.analysesThisMonth} <small>runs</small>
          </div>
          <div className="foot">{usage.creditsUsed} credits used</div>
        </div>
      </div>

      <div className="split section">
        <section className="card" aria-labelledby="watchlist-heading">
          <div className="card-head">
            <h2 id="watchlist-heading">Watchlist</h2>
            <span className="badge">{rows.length} of {watchlist.limit}</span>
            <div className="grow" />
            <Link href="/search" className="head-link">
              Browse universe <IconChevron size={11} />
            </Link>
          </div>

          {isEmpty ? (
            <div className="empty empty-watchlist">
              <div className="big">Nothing tracked yet.</div>
              <p>
                Add liquid names to start. These are examples of supported instruments,
                not recommendations.
              </p>
              <div className="suggest-row">
                {["AAPL", "NVDA", "SPY"].map((symbol) => (
                  <span key={symbol} className="suggest-chip">{symbol}</span>
                ))}
              </div>
              <Link href="/search" className="btn btn-primary btn-sm">
                Search instruments <IconArrow size={13} />
              </Link>
            </div>
          ) : (
            <table className="table">
              <caption className="visually-hidden">
                Watchlist. Demo data: sample prices, not live market data.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Instrument</th>
                  <th scope="col">Type</th>
                  <th scope="col" className="r">Last</th>
                  <th scope="col" className="r">Day</th>
                  <th scope="col" className="r">Volume</th>
                  <th scope="col"><span className="visually-hidden">Watchlist actions</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((instrument, index) => (
                  <tr key={instrument.symbol}>
                    <td>
                      <Link href={"/analysis/" + instrument.symbol} className="sym">
                        {instrument.symbol}
                      </Link>
                      <span className="sub">{instrument.name}</span>
                    </td>
                    <td><Badge>{instrument.type}</Badge></td>
                    <td className="r num-col">
                      {instrument.price !== null ? formatPrice(instrument.price) : "—"}
                    </td>
                    <td
                      className={
                        "r num-col " +
                        (instrument.changePct === null ? "muted" : instrument.changePct >= 0 ? "up" : "down")
                      }
                    >
                      {instrument.changePct !== null ? formatPercent(instrument.changePct) : "—"}
                    </td>
                    <td className="r num-col muted">
                      {instrument.avgVolume !== null ? formatVolume(instrument.avgVolume) : "—"}
                    </td>
                    <td className="r row-actions">
                      <WatchlistMover symbols={symbols} index={index} />
                      <WatchlistToggle symbol={instrument.symbol} inWatchlist compact />
                      <Link
                        href={"/analysis/" + instrument.symbol}
                        className="icon-btn"
                        aria-label={"Open " + instrument.symbol + " analysis"}
                      >
                        <IconChevron size={14} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="card-foot">
            <span className="badge warn">Demo</span> {COPY.home.watchlistNote}
          </p>
        </section>

        <div className="stack">
          <section className="card" aria-labelledby="month-heading">
            <div className="card-head">
              <h2 id="month-heading">Your month</h2>
              <div className="grow" />
              <Link href="/settings/billing" className="head-link">
                Billing <IconChevron size={11} />
              </Link>
            </div>
            <div className="card-body">
              <div className="meter-head">
                <span>{usage.plan} plan · credits used</span>
                <b className="num">{usage.creditsUsed} / {usage.creditsTotal}</b>
              </div>
              <div
                className="meter"
                role="img"
                aria-label={`${usage.creditsUsed} of ${usage.creditsTotal} credits used`}
              >
                <span style={{ width: Math.min(100, pctUsed) + "%" }} />
              </div>
              <div className="usage-rows">
                <div className="kv"><span>Analyses</span><b>{usage.analysesThisMonth}</b></div>
                <div className="kv"><span>Remaining</span><b>{usage.creditsRemaining}</b></div>
                <div className="kv"><span>Max watchlist</span><b>{watchlist.limit}</b></div>
              </div>
              <p className="levels-note">{COPY.home.usageNote}</p>
            </div>
          </section>

        </div>
      </div>

      <section className="section" aria-labelledby="recent-heading">
        <div className="section-head">
          <h2 className="section-title" id="recent-heading">Recent analyses</h2>
          <div className="grow" />
          <Link href="/history">View history</Link>
        </div>
        {recent.length === 0 ? (
          <section className="card empty-panel" aria-labelledby="recent-empty">
            <div className="empty">
              <div className="big" id="recent-empty">No analyses yet.</div>
              <p>{COPY.home.recentEmpty}</p>
              <Link href="/search" className="btn btn-sm" style={{ marginTop: 12 }}>
                Browse instruments
              </Link>
            </div>
          </section>
        ) : (
          <div className="card">
            <table className="table">
              <caption className="visually-hidden">Recent analyses</caption>
              <thead>
                <tr>
                  <th scope="col">Instrument</th>
                  <th scope="col">Depth</th>
                  <th scope="col">Created</th>
                  <th scope="col">Status</th>
                  <th scope="col"><span className="visually-hidden">Open</span></th>
                </tr>
              </thead>
              <tbody>
                {recent.map(({ run, instrument }) => (
                  <tr key={run.id}>
                    <td>
                      <Link href={"/analysis/" + run.symbol} className="sym">{run.symbol}</Link>
                      <span className="sub">{instrument?.name ?? run.name}</span>
                    </td>
                    <td><Badge tone={run.depth === "advanced" ? "accent" : undefined}>{depthLabel[run.depth] ?? run.depth}</Badge></td>
                    <td className="muted">{formatTimestamp(run.createdAt)}</td>
                    <td><Badge>{run.status}</Badge></td>
                    <td className="r">
                      <Link href={"/analysis/" + run.symbol} className="icon-btn" aria-label={"Open " + run.symbol}>
                        <IconChevron size={14} />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="section" aria-labelledby="how-heading">
        <div className="section-head">
          <h2 className="section-title" id="how-heading">{COPY.home.how}</h2>
        </div>
        <div className="grid-3">
          {COPY.home.cards.map((card, index) => (
            <div className="note-card" key={card.title}>
              {index === 1 ? <IconChart size={16} /> : <IconLock size={16} />}
              <h3>{card.title}</h3>
              <p>{card.body}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="provenance">
        <span><b>Prices</b> {COPY.data.chip.toLowerCase()} · {formatTimestamp(meta.asOf)}</span>
        <span><b>Coverage</b> selected US stocks and ETFs</span>
        <span style={{ marginLeft: "auto" }}>{COPY.research}</span>
      </footer>
    </>
  );
}
