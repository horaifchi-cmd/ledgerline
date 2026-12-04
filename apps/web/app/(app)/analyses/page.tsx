import Link from "next/link";

import { getAnalyses, getInstruments, getMe } from "@/lib/api";
import { formatPercent, formatPrice, formatTimestamp } from "@/lib/format";
import { Badge, Eyebrow } from "@/components/ui";
import { IconArrow, IconChevron } from "@/components/icons";

export const metadata = { title: "Analyses" };

const depthLabel: Record<string, string> = { basic: "Basic", deep: "Deep", advanced: "Advanced" };

export default async function AnalysesPage() {
 const [history, instruments, me] = await Promise.all([getAnalyses({ limit: 24 }), getInstruments(), getMe()]);
 const runs = history.items;
 const covered = new Set(runs.map((run) => run.symbol));

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Library · {history.total} saved</Eyebrow>
          <h1 className="display">
            Saved work, <em>kept exact.</em>
          </h1>
          <p className="sub">
            Every entry pins the instrument, depth, and snapshot it was computed from. Coverage
            below shows which instruments in the supported universe have a saved analysis.
          </p>
        </div>
        <div className="head-actions">
 <Link href="/history" className="btn">Full archive</Link>
          <Link href="/search" className="btn btn-primary">New analysis</Link>
        </div>
      </div>

      {runs.length === 0 ? (
        <section className="card empty-panel section" aria-labelledby="empty-library">
          <div className="empty">
            <div className="big" id="empty-library">The library is empty.</div>
            <p>
              No analyses are stored for this account yet. Find a supported name, then generate
              a deterministic report from the chart workspace. Credits are charged only after
              a report is stored.
            </p>
            <Link href="/search" className="btn btn-primary btn-sm" style={{ marginTop: 12 }}>
              Find an instrument <IconArrow size={13} />
            </Link>
          </div>
        </section>
      ) : (
        <div className="grid-2 section">
          {runs.map((run) => {
            const instrument = instruments.find((row) => row.symbol === run.symbol);
            return (
              <Link key={run.id} href={"/analyses/" + run.id} className="run-card">
                <div className="run-card-head">
                  <span className="sym-lg">{run.symbol}</span>
                  <span className="grow" />
                  <Badge tone={run.depth === "advanced" ? "accent" : undefined}>{depthLabel[run.depth] ?? run.depth}</Badge>
                  <Badge tone="warn">{run.status}</Badge>
                </div>
                <div className="run-card-name">{instrument?.name ?? run.name}</div>
                <div className="run-card-title">{run.title}</div>
 <div className="run-card-title">{run.timeframe} context · {depthLabel[run.depth] ?? run.depth} depth · v{run.latestVersion}</div>
                <div className="run-card-foot">
                  <span className="num">{instrument?.price != null ? formatPrice(instrument.price) : "—"}</span>
                  <span className={"num " + ((instrument?.changePct ?? 0) >= 0 ? "up" : "down")}>
                    {instrument?.changePct != null ? formatPercent(instrument.changePct) : ""}
                  </span>
                  <span className="grow" />
                  <time dateTime={run.updatedAt}>{formatTimestamp(run.updatedAt)}</time>
                  <IconChevron size={13} />
                </div>
              </Link>
            );
          })}
        </div>
      )}

      <section className="section" aria-labelledby="coverage-heading">
        <div className="section-head">
          <h2 className="section-title" id="coverage-heading">Universe coverage</h2>
          <div className="grow" />
          <span className="badge">{covered.size} of {instruments.length} analysed</span>
        </div>
        <div className="card card-body">
          <div className="coverage">
            {instruments.map((instrument) => (
              <Link
                key={instrument.symbol}
                href={"/analysis/" + instrument.symbol}
                className={"coverage-chip" + (covered.has(instrument.symbol) ? " has" : "")}
                title={instrument.name}
              >
                {instrument.symbol}
              </Link>
            ))}
          </div>
          <p className="levels-note">
            Coverage is the reference universe served by the API, not a market-wide scan.
            Prices are synthetic and marked delayed. Reports are computed by the deterministic
            server engine from stored bars. Narration is optional and fail-closed when no
            provider is configured; there is no order path.
          </p>
        </div>
      </section>

      <p className="provenance">
        <span><b>Plan</b> {me.entitlements.plan}</span>
        <span><b>Coverage</b> {instruments.length} US-listed names</span>
        <span><b>Engine</b> deterministic · 1.0.0</span>
        <span style={{ marginLeft: "auto" }}>Research only · not investment advice</span>
      </p>
    </>
  );
}
