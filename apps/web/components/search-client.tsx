"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { IconChevron, IconSearch, IconX } from "@/components/icons";
import { Badge } from "@/components/ui";
import { formatCompact, formatPercent, formatPrice, formatVolume } from "@/lib/format";
import type { SearchResponse } from "@/lib/types";

type Filter = "all" | "stock" | "etf";

const FILTERS: Array<{ id: Filter; label: string }> = [
  { id: "all", label: "All" },
  { id: "stock", label: "Stocks" },
  { id: "etf", label: "ETFs" },
];

const SUGGESTIONS = ["AAPL", "NVDA", "SPY"];

type State = {
  status: "loading" | "ready" | "error";
  data: SearchResponse | null;
  message?: string;
};

export function SearchClient({ universeSize, asOf }: { universeSize: number; asOf: string }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [state, setState] = useState<State>({ status: "loading", data: null });
  const [nonce, setNonce] = useState(0);
  const pathname = usePathname();

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setState((current) => ({ ...current, status: "loading" }));
      try {
        const params = new URLSearchParams({ q: query.trim(), type: filter, limit: "50" });
        const response = await fetch(`/api/instruments?${params.toString()}`, {
          signal: controller.signal,
          cache: "no-store",
        });
        if (!response.ok) {
          const payload = (await response.json().catch(() => null)) as
            | { detail?: { code?: string; message?: string } }
            | null;
          const code = payload?.detail?.code;
          const message =
            response.status === 429
              ? "Too many searches. Wait a moment and try again."
              : response.status === 401
                ? "Your session expired. Sign in again."
                : (payload?.detail?.message ?? "Search is unavailable. Try again.");
          setState({ status: "error", data: null, message: code === "rate_limited" ? message : message });
          return;
        }
        setState({ status: "ready", data: (await response.json()) as SearchResponse });
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setState({ status: "error", data: null, message: "Search is unavailable. Try again." });
      }
    }, query.trim() ? 220 : 0);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [query, filter, nonce, pathname]);

  const items = state.data?.items ?? [];
  const done = state.status === "ready";
  const total = state.data?.total ?? 0;

  return (
    <section className="card search-card" aria-labelledby="search-heading">
      <h2 id="search-heading" className="visually-hidden">Instrument search</h2>
      <div className="search-bar">
        <div className="searchbox">
          <IconSearch size={17} />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ticker, company, sector, or industry"
            aria-label="Search instruments"
            aria-describedby="search-status"
            autoComplete="off"
            spellCheck={false}
          />
          {query ? (
            <button type="button" className="icon-btn" onClick={() => setQuery("")} aria-label="Clear search">
              <IconX size={14} />
            </button>
          ) : (
            <span className="kbd">/</span>
          )}
        </div>
        <div className="filter-row" role="group" aria-label="Filter by instrument type">
          {FILTERS.map((option) => (
            <button
              key={option.id}
              type="button"
              className="tf"
              aria-pressed={filter === option.id}
              onClick={() => setFilter(option.id)}
            >
              {option.label}
            </button>
          ))}
          <span className="result-count num" id="search-status" role="status" aria-live="polite">
            {state.status === "loading"
              ? "Searching…"
              : state.status === "error"
                ? "Search failed"
                : `${items.length} of ${total} ${total === 1 ? "instrument" : "instruments"}`}
          </span>
        </div>
      </div>

      {state.status === "error" ? (
        <div className="empty" role="alert">
          <div className="big">Search did not run.</div>
          <p>{state.message}</p>
          <button type="button" className="btn btn-sm" onClick={() => setNonce((n) => n + 1)} style={{ marginTop: 12 }}>
            Try again
          </button>
        </div>
      ) : done && items.length === 0 ? (
        <div className="empty">
          <div className="big">No match.</div>
          <p>
            {query.trim() ? `“${query.trim()}”` : "Nothing"} is not in the supported universe.
            {" "}Coverage is deliberately small: US-listed common stock and ETFs, nothing else.
          </p>
          {query.trim() ? (
            <div className="suggest-row">
              <span className="muted">Try an example:</span>
              {SUGGESTIONS.map((symbol) => (
                <button key={symbol} type="button" className="tf" onClick={() => setQuery(symbol)}>
                  {symbol}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      ) : (
        <table className="table results-table" aria-busy={state.status === "loading"}>
          <caption className="visually-hidden">
            Search results. Prices are synthetic sample quotes, not a market feed.
          </caption>
          <thead>
            <tr>
              <th scope="col">Instrument</th>
              <th scope="col">Type</th>
              <th scope="col">Sector</th>
              <th scope="col" className="r">Last</th>
              <th scope="col" className="r">Day</th>
              <th scope="col"><span className="visually-hidden">Open</span></th>
            </tr>
          </thead>
          <tbody>
            {items.map((instrument) => (
              <tr key={instrument.symbol}>
                <td>
                  <Link href={"/analysis/" + instrument.symbol} className="sym">
                    {instrument.symbol}
                  </Link>
                  <span className="sub">
                    {instrument.name} · {instrument.exchange}
                  </span>
                </td>
                <td><Badge>{instrument.type}</Badge></td>
                <td className="muted">{instrument.sector ?? "—"}</td>
                <td className="r num-col">
                  {instrument.price !== null ? formatPrice(instrument.price) : <span className="muted">No quote</span>}
                </td>
                <td
                  className={
                    "r num-col " +
                    (instrument.changePct === null ? "muted" : instrument.changePct >= 0 ? "up" : "down")
                  }
                >
                  {instrument.changePct !== null ? (
                    <span>
                      {instrument.changePct >= 0 ? "▲" : "▼"} {formatPercent(instrument.changePct)}
                    </span>
                  ) : (
                    "—"
                  )}
                </td>
                <td className="r">
                  {instrument.selectable ? (
                    <Link
                      href={"/analysis/" + instrument.symbol}
                      className="icon-btn"
                      aria-label={"Open " + instrument.symbol + " analysis"}
                    >
                      <IconChevron size={14} />
                    </Link>
                  ) : (
                    <span className="muted" aria-label="No verified data mapping">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <p className="card-foot">
        <span className="badge warn">Sample</span> Prices are synthetic and marked delayed;
        {" "}{universeSize} instruments in the reference universe · snapshot
        {new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" }).format(new Date(asOf))}.
        {" "}Sectors, exchanges, and names come from the database. Press <span className="kbd">⌘K</span> anywhere.
      </p>
    </section>
  );
}
