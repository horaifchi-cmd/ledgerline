import Link from "next/link";

import { getAnalyses, getMe, getUsage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { Badge, Eyebrow } from "@/components/ui";
import { IconArrow, IconChevron, IconLock, IconSearch } from "@/components/icons";
import { RestoreAnalysisForm } from "@/components/analysis-manage";
import type { AnalysisHistoryQuery, Depth, Timeframe } from "@/lib/types";

export const metadata = { title: "History" };

const depthLabel: Record<string, string> = { basic: "Basic", deep: "Deep", advanced: "Advanced" };
const timeframes = ["1D", "4H", "1H", "30m", "15m"] as const;
const depths = ["basic", "deep", "advanced"] as const;
const statuses = [
  { value: "", label: "Any status" },
  { value: "succeeded", label: "Succeeded" },
  { value: "failed", label: "Failed" },
  { value: "insufficient_history", label: "Insufficient history" },
];

function first(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value[0] ?? "";
  return value ?? "";
}

function parseLimit(value: string): number {
 if (!value.trim()) return 12;
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 12;
  return Math.min(50, Math.max(1, Math.trunc(parsed)));
}

function hrefWith(filters: Record<string, string>, cursor?: string) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  if (cursor) params.set("cursor", cursor);
  const encoded = params.toString();
  return encoded ? `/history?${encoded}` : "/history";
}

export default async function HistoryPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const params = await searchParams;
  const rawQuery = first(params.q).slice(0, 120);
  const rawSymbol = first(params.symbol).trim().toUpperCase().slice(0, 10);
  const rawTimeframe = first(params.timeframe);
  const rawDepth = first(params.depth);
  const rawStatus = first(params.status);
  const includeDeleted = first(params.includeDeleted) === "true";
  const cursor = first(params.cursor);
  const limit = parseLimit(first(params.limit));

  const query: AnalysisHistoryQuery = {
    q: rawQuery || undefined,
    symbol: rawSymbol || undefined,
    timeframe: timeframes.includes(rawTimeframe as Timeframe) ? (rawTimeframe as Timeframe) : undefined,
    depth: depths.includes(rawDepth as Depth) ? (rawDepth as Depth) : undefined,
    status: statuses.some((item) => item.value === rawStatus) ? rawStatus || undefined : undefined,
    includeDeleted,
    cursor: cursor || undefined,
    limit,
  };

  const [history, usage, me] = await Promise.all([getAnalyses(query), getUsage(), getMe()]);
  const filtersForLinks = {
    q: rawQuery,
    symbol: rawSymbol,
    timeframe: query.timeframe ?? "",
    depth: query.depth ?? "",
    status: query.status ?? "",
    includeDeleted: includeDeleted ? "true" : "",
    limit: String(limit),
  };
  const filtered = Boolean(rawQuery || rawSymbol || query.timeframe || query.depth || query.status || includeDeleted);
  const newestVersion = history.items.reduce((total, run) => total + run.latestVersion, 0);

  return (
    <>
      <div className="page-head archive-head">
        <div className="grow">
          <Eyebrow>Archive · {me.entitlements.historyMonths}-month retention</Eyebrow>
          <h1 className="display">
            The research <em>record.</em>
          </h1>
          <p className="sub">
            Every saved run and every appended version, searchable by title, symbol, timeframe,
            depth, or status. Nothing here is a live feed: reports are synthetic fixtures, frozen
            at the moment they were generated.
          </p>
        </div>
        <div className="archive-count" aria-label={`${history.total} analyses matched`}>
          <span className="label">Matched</span>
          <span className="big num">{history.total}</span>
          <span className="foot">{history.items.length} on this page</span>
        </div>
      </div>

      <form className="history-query" method="get" role="search">
        <div className="query-primary">
          <label className="query-search" htmlFor="history-q">
            <IconSearch size={13} />
            <span className="visually-hidden">Search history</span>
            <input
              id="history-q"
              name="q"
              type="search"
              defaultValue={rawQuery}
              maxLength={120}
              placeholder="Search titles or symbols"
            />
          </label>
          <button className="btn btn-primary btn-sm" type="submit">Run query <IconArrow size={12} /></button>
        </div>
        <div className="query-filters">
          <label>
            <span className="field-label">Symbol</span>
            <input name="symbol" defaultValue={rawSymbol} maxLength={10} placeholder="Any" />
          </label>
          <label>
            <span className="field-label">Timeframe</span>
            <select name="timeframe" defaultValue={query.timeframe ?? ""}>
              <option value="">Any</option>
              {timeframes.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
          </label>
          <label>
            <span className="field-label">Depth</span>
            <select name="depth" defaultValue={query.depth ?? ""}>
              <option value="">Any</option>
              {depths.map((item) => <option key={item} value={item}>{depthLabel[item]}</option>)}
            </select>
          </label>
          <label>
            <span className="field-label">Status</span>
            <select name="status" defaultValue={query.status ?? ""}>
              {statuses.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </select>
          </label>
          <label className="query-check">
            <input type="checkbox" name="includeDeleted" value="true" defaultChecked={includeDeleted} />
            <span>Include trash</span>
          </label>
          <Link href="/history" className="btn btn-ghost btn-sm">Reset</Link>
        </div>
      </form>

      <div className="stats archive-stats">
        <div className="stat">
          <div className="label">Runs matched</div>
          <div className="value">{history.total} <small>{history.total === 1 ? "run" : "runs"}</small></div>
          <div className="foot">{filtered ? "Filtered view" : "All retained analyses"}</div>
        </div>
        <div className="stat">
          <div className="label">Latest versions indexed</div>
          <div className="value">{newestVersion} <small>versions</small></div>
          <div className="foot">Old versions stay viewable and comparable</div>
        </div>
        <div className="stat">
          <div className="label">Credits committed</div>
          <div className="value">{usage.creditsUsed} <small>this month</small></div>
          <div className="foot">{usage.creditsRemaining} of {usage.creditsTotal} left on {usage.plan}</div>
        </div>
      </div>

      <div className="card section archive-section">
        <div className="card-head">
          <h2>Saved analyses</h2>
          <div className="grow" />
          <span className="label">{filtered ? "Query result" : "Newest first"}</span>
        </div>
        {history.items.length === 0 ? (
          <div className="empty empty-history">
            <div className="big">{filtered ? "No runs match this query." : "No saved analyses."}</div>
            <p>
              {filtered
                ? "Loosen the filters or clear the search. The archive only contains analyses actually stored for this account."
                : "Nothing has been run, so there is nothing to retain or replay. Generate an analysis from a supported instrument; every stored report keeps its snapshot, evidence ids, and hashes."}
            </p>
            <Link href={filtered ? "/history" : "/search"} className="btn btn-sm" style={{ marginTop: 12 }}>
              {filtered ? "Clear filters" : "Browse instruments"} <IconArrow size={13} />
            </Link>
          </div>
        ) : (
          <div className="archive-list">
            {history.items.map((run) => {
              const deleted = run.deletedAt !== null;
              return (
                <article className={"archive-row" + (deleted ? " is-deleted" : "")} key={run.id}>
                  <div className="archive-mark" aria-hidden="true">{run.symbol.slice(0, 1)}</div>
                  <div className="archive-main">
                    <div className="archive-title-row">
                      <span className="sym">{run.symbol}</span>
                      <Link href={`/analyses/${run.id}`} className="archive-title" tabIndex={deleted ? -1 : undefined}>
                        {run.title}
                      </Link>
                    </div>
                    <div className="archive-sub">
                      <span>{run.name}</span>
                      <span aria-hidden="true">·</span>
                      <span>{run.timeframe}</span>
                      <span aria-hidden="true">·</span>
                      <span>{depthLabel[run.depth] ?? run.depth} depth</span>
                    </div>
                    <div className="archive-meta">
                      <span className="mono">v{run.latestVersion}</span>
                      <span>Updated {formatTimestamp(run.updatedAt)}</span>
                      {deleted ? <Badge tone="warn">In trash</Badge> : null}
                      <Badge tone={run.status === "succeeded" ? "up" : "warn"}>{run.status.replaceAll("_", " ")}</Badge>
                    </div>
                  </div>
                  <div className="archive-actions">
                    {deleted ? (
                      <RestoreAnalysisForm analysisId={run.id} compact />
                    ) : (
                      <Link className="btn btn-sm" href={`/analyses/${run.id}`}>
                        Open <IconChevron size={12} />
                      </Link>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
        <div className="archive-pagination">
          <span className="label">
            {history.items.length} of {history.total} · 12 per page
          </span>
          <div className="grow" />
          {history.nextCursor ? (
            <Link
              className="btn btn-sm"
              href={hrefWith(filtersForLinks, history.nextCursor)}
              rel="next"
            >
              Older runs <IconArrow size={12} />
            </Link>
          ) : (
            <span className="field-note">End of this query</span>
          )}
        </div>
        <p className="card-foot">
          <IconLock size={12} /> Version history, notes, and exports are persisted with each
          analysis. Trash is reversible and never removes the version record.
        </p>
      </div>
    </>
  );
}
