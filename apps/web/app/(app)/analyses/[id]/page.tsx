import Link from "next/link";
import { notFound } from "next/navigation";

import { ApiError, compareAnalysis, getAnalysis, getMe, getMeta, getInstrument } from "@/lib/api";
import { formatPercent, formatPrice, formatTimestamp } from "@/lib/format";
import type { AnalysisCompare, AnalysisEvidence, AnalysisLevel, AnalysisNarrative } from "@/lib/types";
import { AnalysisCopilot } from "@/components/analysis-copilot";
import {
  AnalysisNoteForm,
  DeleteAnalysisForm,
  RegenerateAnalysisForm,
  RenameAnalysisForm,
} from "@/components/analysis-manage";
import { Badge, Eyebrow } from "@/components/ui";
import { IconArrow, IconChevron, IconInfo, IconLock, IconSpark } from "@/components/icons";

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const analysis = await getAnalysis(id).catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  });
  if (!analysis) notFound();
  return { title: `${analysis.title} · ${analysis.symbol}` };
}

const depthLabel: Record<string, string> = { basic: "Basic", deep: "Deep", advanced: "Advanced" };

function changeTone(value: number) {
  return value >= 0 ? "up" : "down";
}

function evidenceSummary(item: AnalysisEvidence) {
  const value = item.value ?? {};
  const candidates = ["ratio", "value", "price", "count", "status", "label"];
  for (const key of candidates) {
    const current = value[key];
    if (typeof current === "number" || typeof current === "string") return String(current);
  }
  return item.type;
}

function NarrativeCard({ narrative }: { narrative: AnalysisNarrative }) {
  const valid = narrative.status === "ok" && narrative.validation.status === "passed";
  const paragraphs = narrative.paragraphs ?? [];
  return (
    <section className="card narrative-card" aria-labelledby="narrative-heading">
      <div className="card-head">
        <IconSpark size={14} />
        <h2 id="narrative-heading">AI research note</h2>
        <span className="label">Synthetic · evidence-bound</span>
        <div className="grow" />
        <Badge tone={valid ? "up" : "warn"}>{valid ? "Validated" : "Unavailable"}</Badge>
      </div>
      <div className="card-body">
        {valid ? (
          <>
            <p className="narrative-headline">{narrative.headline?.text}</p>
            {narrative.headline?.evidenceIds?.length ? (
              <div className="evidence" aria-label="Headline evidence">
                {narrative.headline.evidenceIds.map((evidenceId) => (
                  <a key={evidenceId} href={`#${evidenceId}`} className="ev">{evidenceId}</a>
                ))}
              </div>
            ) : null}
            <div className="narrative-paragraphs">
              {paragraphs.map((paragraph, index) => (
                <div className="narrative-paragraph" key={`${paragraph.kind}-${index}`}>
                  <span className="narrative-kind">{paragraph.kind.replaceAll("_", " ")}</span>
                  <p>{paragraph.text}</p>
                  <div className="evidence" aria-label={`${paragraph.kind} evidence`}>
                    {paragraph.evidenceIds.map((evidenceId) => (
                      <a key={evidenceId} href={`#${evidenceId}`} className="ev">{evidenceId}</a>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            <p className="narrative-meta">
              Model {narrative.model ?? "not reported"} · prompt {narrative.promptVersion} ·
              {" "}{narrative.attempts} attempt{narrative.attempts === 1 ? "" : "s"} ·
              {" "}{narrative.latencyMs} ms · validation passed
              {narrative.costUsd ? ` · cost ${narrative.costUsd}` : ""}
            </p>
          </>
        ) : (
          <div className="narrative-unavailable" role="status">
            <p>The written summary isn&apos;t available for this report. Every finding below is complete and cited.</p>
          </div>
        )}
      </div>
    </section>
  );
}

function LevelRow({ level }: { level: AnalysisLevel }) {
  return (
    <div className="level-row">
      <span className="lname">
        <span className={"level-role " + (level.role === "Resistance" ? "res" : "sup")} aria-hidden="true">
          {level.role === "Resistance" ? "R" : "S"}
        </span>
        {level.role}
      </span>
      <span className="lpx num">{formatPrice(level.price)}</span>
      <span className="ldist">{level.distancePct.toFixed(2)}%</span>
      <span className="strength" role="img" aria-label={`${level.strength} of 4 strength`}>
        {[1, 2, 3, 4].map((tick) => <span key={tick} className={tick <= level.strength ? "tick on" : "tick"} />)}
      </span>
    </div>
  );
}

function paramValue(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value[0] ?? "";
  return value ?? "";
}

function versionParam(value: string | string[] | undefined): number | null {
  const parsed = Number(paramValue(value));
  if (!Number.isInteger(parsed) || parsed < 1) return null;
  return parsed;
}

export default async function AnalysisReportPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { id } = await params;
  const sp = await searchParams;
  let analysis;
  try {
    analysis = await getAnalysis(id);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
  const [meta, me, instrument] = await Promise.all([
    getMeta().catch(() => null),
    getMe().catch(() => null),
    getInstrument(analysis.symbol).catch(() => null),
  ]);
  const report = analysis.report;
  const facts = report.facts;
  const versions = analysis.versions ?? [];
  const latestVersion = versions[0]?.version ?? 1;
  const requestedFrom = versionParam(sp.from);
  const requestedTo = versionParam(sp.to);
  const compareFrom = versions.some((row) => row.version === requestedFrom)
    ? (requestedFrom as number)
    : Math.max(1, latestVersion - 1);
  const compareTo = versions.some((row) => row.version === requestedTo)
    ? (requestedTo as number)
    : latestVersion;
  const canCompare = versions.length > 1 && compareFrom !== compareTo;
  let comparison: AnalysisCompare | null = null;
  if (canCompare) {
    try {
      comparison = await compareAnalysis(id, compareFrom, compareTo);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
    }
  }

  return (
    <>
      <Eyebrow>
        <Link href="/analyses" className="crumb-link">Analyses</Link>
        <IconChevron size={10} />
        {analysis.symbol} · {analysis.timeframe} · {analysis.depth}
      </Eyebrow>

      <div className="analysis-head report-head">
        <div className="ident">
          <h1 className="sym-title">{analysis.symbol}</h1>
        <div className="report-title serif">{analysis.title}</div>
          <div className="sym-name">
            <span>{analysis.name}</span>
            <span aria-hidden="true">·</span>
            <span>{analysis.exchange}</span>
            <Badge tone="warn">Synthetic</Badge>
            <Badge>Delayed</Badge>
            <Badge tone={analysis.status === "succeeded" ? "up" : "warn"}>{analysis.status}</Badge>
          </div>
          <div className="report-sub">
            Updated {formatTimestamp(analysis.updatedAt)} · created {formatTimestamp(analysis.createdAt)} · {analysis.timeframeLabel} context
          </div>
        </div>
        {/* The header shows the same latest daily quote as every other screen. */}
        <div className="quote">
          {instrument?.price != null && instrument.changePct !== null ? (
            <>
              <span className="px num">{formatPrice(instrument.price)}</span>
              <span className={"chg num " + changeTone(instrument.changePct)}>{formatPercent(instrument.changePct)}</span>
              <span className="quote-meta">latest daily close</span>
              {instrument.price !== facts.price.last || analysis.timeframe !== "1D" ? (
                <span className="quote-meta">
                  in this report: {formatPrice(facts.price.last)}, {formatPercent(facts.price.changePct)} on the {analysis.timeframe} bar
                </span>
              ) : null}
            </>
          ) : (
            <>
              <span className="px num">{formatPrice(facts.price.last)}</span>
              <span className="quote-meta">close when this report was made</span>
            </>
          )}
        </div>
        <div className="head-actions">
          <Link href={`/analysis/${analysis.symbol}`} className="btn">Open chart</Link>
{me?.entitlements.export && !analysis.deletedAt ? (
<a className="btn" href={`/analyses/${analysis.id}/export`} download>
Export .md
</a>
) : null}
          <Link href="/analyses" className="btn btn-primary">New analysis</Link>
        </div>
      </div>

      <dl className="fact-strip report-facts">
        <div><dt>Regime</dt><dd>{report.regime.label}</dd></div>
        <div><dt>Alignment</dt><dd>{report.alignment.summary.replaceAll("_", " ")}</dd></div>
        <div><dt>RSI 14</dt><dd>{facts.momentum.rsi14.toFixed(1)} · {facts.momentum.rsiLabel}</dd></div>
        <div><dt>ATR 14</dt><dd>{formatPrice(facts.volatility.atr14)} · {facts.volatility.atrPct.toFixed(2)}%</dd></div>
        <div><dt>Relative volume</dt><dd>{facts.volume.relative != null ? `${facts.volume.relative.toFixed(2)}×` : "Unavailable"}</dd></div>
        <div><dt>Evidence</dt><dd>{report.evidenceStrength.label}</dd></div>
      </dl>

 {report.narrative ? <NarrativeCard narrative={report.narrative} /> : null}

 <AnalysisCopilot analysisId={analysis.id} />

<section className="card manage-card" aria-labelledby="manage-heading">
<div className="card-head">
<IconLock size={14} />
<h2 id="manage-heading">Manage this analysis</h2>
<div className="grow" />
<Badge>{versions.length} {versions.length === 1 ? "version" : "versions"}</Badge>
</div>
<div className="card-body manage-body">
<div className="manage-grid">
<div className="manage-block">
<RenameAnalysisForm analysisId={analysis.id} title={analysis.title} />
</div>
<div className="manage-block">
<RegenerateAnalysisForm
analysisId={analysis.id}
timeframe={analysis.timeframe}
depth={analysis.depth}
canUseAdvanced={me?.entitlements.advancedDepth ?? false}
/>
</div>
</div>
<div className="manage-footer">
<div className="export-block">
<span className="field-label">Document export</span>
{me?.entitlements.export ? (
<a className="btn btn-sm" href={`/analyses/${analysis.id}/export`} download>Download Markdown</a>
) : (
<p className="field-note"><IconLock size={10} /> Markdown export requires an Elite entitlement.</p>
)}
<p className="field-note">Deterministic server-generated Markdown. The export includes synthetic-data and no-advice labels.</p>
</div>
<DeleteAnalysisForm analysisId={analysis.id} />
</div>
</div>
</section>

<div className="history-detail-grid">
<section className="card versions-card" aria-labelledby="versions-heading">
<div className="card-head">
<h2 id="versions-heading">Version ledger</h2>
<div className="grow" />
<Badge tone="accent">v{latestVersion} current</Badge>
</div>
{versions.length === 0 ? (
<div className="empty">No version rows were stored for this report.</div>
) : (
<ol className="version-list">
{versions.map((row) => (
<li key={row.version} className={"version-item" + (row.version === latestVersion ? " is-current" : "")}>
<span className="version-number mono">v{row.version}</span>
<div className="version-main">
<div className="version-title">
<strong>{row.timeframe} · {depthLabel[row.depth] ?? row.depth} depth</strong>
{row.version === latestVersion ? <Badge tone="up">Latest</Badge> : null}
</div>
<p>{formatTimestamp(row.createdAt)} · {row.sectionCount} sections · {row.evidenceCount} evidence ids</p>
<p className="hash" title={row.outputHash ?? undefined}>{row.outputHash ? row.outputHash.slice(0, 20) + "…" : "No output hash"}</p>
</div>
<Link
className="btn btn-sm"
href={`/analyses/${analysis.id}?from=${row.version}&to=${latestVersion}`}
>
Compare to v{latestVersion}
</Link>
</li>
))}
</ol>
)}
<p className="card-foot">Versions append; they never overwrite. A regeneration charges once and stores a new immutable snapshot.</p>
</section>

<section className="card compare-card" aria-labelledby="compare-heading">
<div className="card-head">
<h2 id="compare-heading">Version comparison</h2>
<div className="grow" />
<Badge tone={comparison?.changed ? "warn" : undefined}>{comparison?.changed ? "Changed" : "No material change"}</Badge>
</div>
<div className="card-body">
{versions.length < 2 ? (
<div className="empty">
<div className="big">One version stored.</div>
<p>Regenerate with a new timeframe or depth to compare the stored evidence and section copy.</p>
</div>
) : (
<>
<form className="compare-controls" method="get">
<label><span className="field-label">From</span><select name="from" defaultValue={String(compareFrom)}>{versions.map((row) => <option key={row.version} value={row.version}>v{row.version} · {row.timeframe}</option>)}</select></label>
<label><span className="field-label">To</span><select name="to" defaultValue={String(compareTo)}>{versions.map((row) => <option key={row.version} value={row.version}>v{row.version} · {row.timeframe}</option>)}</select></label>
<button className="btn btn-sm" type="submit">Compare</button>
</form>
{comparison ? (
<div className="compare-result">
<div className="compare-summary">
<span className="mono">v{comparison.fromVersion} → v{comparison.toVersion}</span>
<span>{formatTimestamp(comparison.fromCreatedAt)} → {formatTimestamp(comparison.toCreatedAt)}</span>
</div>
{comparison.sections.filter((row) => row.before !== row.after).length > 0 ? (
<div className="diff-list">
{comparison.sections.filter((row) => row.before !== row.after).map((row) => (
<article className="diff-section" key={row.key}>
<h3>{row.title}</h3>
<div className="diff-grid">
<div><span className="diff-label">v{comparison.fromVersion}</span><p>{row.before ?? "Not present in this version."}</p></div>
<div><span className="diff-label">v{comparison.toVersion}</span><p>{row.after ?? "Not present in this version."}</p></div>
</div>
</article>
))}
</div>
) : (
<p className="field-note">Section copy is identical across these versions.</p>
)}
<div className="compare-evidence">
<div><span className="field-label">Evidence added</span><p>{comparison.evidenceAdded.length === 0 ? "None" : comparison.evidenceAdded.map((item) => item.id).join(" · ")}</p></div>
<div><span className="field-label">Evidence removed</span><p>{comparison.evidenceRemoved.length === 0 ? "None" : comparison.evidenceRemoved.map((item) => item.id).join(" · ")}</p></div>
<div><span className="field-label">Evidence changed</span><p>{comparison.evidenceChanged.length === 0 ? "None" : comparison.evidenceChanged.map((item) => item.evidenceId).join(" · ")}</p></div>
</div>
</div>
) : (
<div className="empty">Choose two distinct versions to compare.</div>
)}
</>
)}
</div>
</section>
</div>

<section className="card notes-card" aria-labelledby="notes-heading">
<div className="card-head">
<h2 id="notes-heading">Research notes</h2>
<div className="grow" />
<Badge>{analysis.notes.length} {analysis.notes.length === 1 ? "annotation" : "annotations"}</Badge>
</div>
<div className="card-body notes-body">
{analysis.notes.length === 0 ? (
<div className="empty"><div className="big">No annotations yet.</div><p>Notes attach to the latest stored version and are visible only in this account.</p></div>
) : (
<ol className="note-list">
{analysis.notes.map((note) => (
<li key={note.id} className="note-item">
<div className="note-meta">
<span className="mono">v{note.version}</span>
<time dateTime={note.createdAt}>{formatTimestamp(note.createdAt)}</time>
</div>
<p>{note.body}</p>
</li>
))}
</ol>
)}
<AnalysisNoteForm analysisId={analysis.id} />
</div>
</section>

      <div className="analysis-grid">
        <div className="stack">
          {analysis.sections.map((section) => (
            <article key={section.key} className="card report-section" aria-labelledby={`section-${section.key}`}>
              <div className="card-head">
                <span className="section-index">{String(section.ordinal + 1).padStart(2, "0")}</span>
                <h2 id={`section-${section.key}`}>{section.title}</h2>
                <div className="grow" />
                <Badge tone={section.status === "ok" ? "up" : "warn"}>{section.status.replaceAll("_", " ")}</Badge>
              </div>
              <div className="card-body report-copy">
                <p>{section.body}</p>
                <div className="evidence" aria-label="Section evidence">
                  {section.evidenceIds.map((evidenceId) => (
                    <a key={evidenceId} href={`#${evidenceId}`} className="ev">{evidenceId}</a>
                  ))}
                </div>
              </div>
            </article>
          ))}

          <section className="card" aria-labelledby="limitations-heading">
            <div className="card-head">
              <IconInfo size={14} />
              <h2 id="limitations-heading">Limitations</h2>
            </div>
            <div className="card-body">
              <ul className="limitations">
                {report.limitations.map((item) => <li key={item}>{item}</li>)}
              </ul>
            </div>
          </section>
        </div>

        <aside className="context" aria-label="Report reference">
          <section className="ctx-card" aria-labelledby="levels-heading">
            <div className="ctx-head">
              <h3 id="levels-heading">Levels</h3>
              <div className="grow" />
              <Badge>{facts.levels.length} mapped</Badge>
            </div>
            <div className="ctx-body">
              {facts.levels.map((level) => <LevelRow key={level.id} level={level} />)}
              <p className="levels-note">
                Clustered from stored swing pivots and moving averages at 0.35 ATR.
                Distance is measured from the last stored close.
              </p>
            </div>
          </section>

          <section className="ctx-card" aria-labelledby="scenarios-heading">
            <div className="ctx-head">
              <h3 id="scenarios-heading">Conditional scenarios</h3>
              <div className="grow" />
              <Badge>Not forecasts</Badge>
            </div>
            <div>
              {report.scenarios.map((scenario) => (
                <article key={scenario.title} className="scenario">
                  <div className="top">
                    <h4>{scenario.title}</h4>
                    <Badge tone={scenario.bias === "Constructive" ? "up" : scenario.bias === "Cautious" ? "down" : undefined}>
                      {scenario.bias}
                    </Badge>
                  </div>
                  <p><b>Trigger.</b> {scenario.trigger}</p>
                  <p><b>Confirmation.</b> {scenario.confirmation}</p>
                  <p className="inv">Invalidation · {scenario.invalidation}</p>
                  <div className="evidence" style={{ marginTop: 8 }}>
                    {scenario.evidenceIds.map((evidenceId) => (
                      <a key={evidenceId} href={`#${evidenceId}`} className="ev">{evidenceId}</a>
                    ))}
                  </div>
                </article>
              ))}
            </div>
          </section>

          <section className="ctx-card" aria-labelledby="integrity-heading">
            <div className="ctx-head">
              <h3 id="integrity-heading">Integrity</h3>
              <div className="grow" />
              <Badge tone="accent">{analysis.engineVersion}</Badge>
            </div>
            <div className="ctx-body">
              <div className="kv"><span>Engine</span><b>{analysis.engineVersion}</b></div>
              <div className="kv"><span>Method</span><b className="hash">{analysis.methodVersion}</b></div>
              <div className="kv"><span>Schema</span><b>{analysis.reportSchemaVersion ?? report.schemaVersion}</b></div>
              <div className="kv"><span>Input hash</span><b className="hash" title={analysis.inputHash}>{analysis.inputHash.slice(0, 16)}…</b></div>
              <div className="kv"><span>Output hash</span><b className="hash" title={analysis.outputHash}>{analysis.outputHash.slice(0, 16)}…</b></div>
              <div className="kv"><span>Credits charged</span><b>{analysis.creditsCharged}</b></div>
              <p className="levels-note">
                Re-running the same inputs reproduces the output hash. Persisted evidence
                is tied to this version, not recomputed in the browser.
              </p>
            </div>
          </section>

          <section className="ctx-card" aria-labelledby="evidence-index-heading">
            <div className="ctx-head">
              <h3 id="evidence-index-heading">Evidence index</h3>
              <div className="grow" />
              <Badge>{analysis.evidence.length} ids</Badge>
            </div>
            <div className="ctx-body">
              <ul className="evidence-index">
                {analysis.evidence.map((item) => (
                  <li key={item.id} id={item.id}>
                    <div className="evidence-index-head">
                      <span className="mono">{item.id}</span>
                      <span className="badge">{item.type}</span>
                    </div>
                    <div className="evidence-index-body">
                      <span>{evidenceSummary(item)}</span>
                      <span className="muted">{item.source} · {item.quality}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </section>
        </aside>
      </div>

      <footer className="provenance">
        <span><b>Report</b> {analysis.id.slice(0, 8)}</span>
        <span><b>Data as of</b> {analysis.dataAsOf ? formatTimestamp(analysis.dataAsOf) : "—"}</span>
        <span><b>Engine</b> {analysis.engineVersion} · methodology {analysis.methodVersion}</span>
        <span><b>Plan</b> {me?.entitlements.plan ?? "research workspace"}</span>
        <span style={{ marginLeft: "auto" }}>Research only · not investment advice</span>
      </footer>

      <p className="levels-note report-disclaimer">
        {meta?.disclaimer ?? "Synthetic fixture data for interface development. Not live market data, not a recommendation, and not investment advice."}
        {" "}The deterministic engine emits conditional research, never a probability, target, order, or execution path.
      </p>
    </>
  );
}
