import type { Facts } from "@/lib/chart-facts.mjs";
import { formatPrice, formatPercent } from "@/lib/format";
import { Badge } from "@/components/ui";
import { IconInfo, IconLock } from "@/components/icons";
import { COPY } from "@/lib/copy";
import { checkSummary } from "@/lib/checks.mjs";
import { ordinal } from "@/lib/ordinal.mjs";

function pivotDate(iso: string) {
  return new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

function Strength({ value }: { value: number }) {
  return (
    <span className="strength" role="img" aria-label={"Strength " + value + " of 4"}>
      {[1, 2, 3, 4].map((tick) => (
        <span key={tick} className={tick <= value ? "tick on" : "tick"} />
      ))}
    </span>
  );
}

export function AnalysisContext({ facts, price, sym }: { facts: Facts; price: number; sym: string }) {
  const passed = facts.trend.passed.filter(Boolean).length;
  const trendTone = passed >= 3 ? "up" : passed <= 1 ? "down" : undefined;

  return (
    <div className="context">
      <section className="ctx-card" aria-labelledby="trend-heading">
        <div className="ctx-head">
          <h2 id="trend-heading">{COPY.chart.trendTitle(facts.timeframe)}</h2>
          <div className="grow" />
          <Badge tone={trendTone} dot>{checkSummary(facts.trend.passed)}</Badge>
        </div>
        <div className="ctx-body">
          <div className="regime-row">
            <div className="big">{facts.trend.label}</div>
            <span className="badge warn">Demo</span>
          </div>
          <ul className="check-list">
            {facts.trend.checks.map((check, index) => {
              const ok = facts.trend.passed[index] === true;
              return (
                <li key={check} className={ok ? "pass" : "fail"}>
                  <span className="mark" aria-hidden="true">{ok ? "✓" : "✗"}</span>
                  <span className="visually-hidden">{ok ? "Passed: " : "Failed: "}</span>
                  <span>{check}</span>
                </li>
              );
            })}
          </ul>
          <div className="kv"><span>{COPY.chart.regimeLabel}</span><b>{facts.regime.label ?? COPY.chart.regimeMissing}</b></div>
          <p className="levels-note">{COPY.chart.context}</p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="structure-heading">
        <div className="ctx-head">
          <h2 id="structure-heading">Swing structure</h2>
          <div className="grow" />
          <Badge>3 bars each side</Badge>
        </div>
        <div className="ctx-body">
          <div className="structure-label">{facts.structure.label}</div>
          <p className="structure-note">{facts.structure.note}</p>
          <ul className="pivot-list">
            {facts.structure.pivots.slice(-4).reverse().map((pivot) => (
              <li key={pivot.t + pivot.type}>
                <span className={"pivot-type " + pivot.type}>
                  {pivot.type === "high" ? "Swing high" : "Swing low"}
                </span>
                <span className="num">{formatPrice(pivot.price)}</span>
                <span className="muted">{pivotDate(pivot.t)}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="levels-heading">
        <div className="ctx-head">
          <h2 id="levels-heading">Key levels</h2>
          <div className="grow" />
          <Badge>{COPY.chart.strengthBadge}</Badge>
        </div>
        <div className="ctx-body">
          {facts.levels.map((level) => (
            <div className="level-row" key={level.id} title={level.sources.join(" · ")}>
              <span className="lname">
                <span className={"level-role " + (level.role === "Resistance" ? "res" : "sup")}>
                  {level.role === "Resistance" ? "R" : "S"}
                </span>
                <span>{level.id}</span>
              </span>
              <span className="lpx num">{formatPrice(level.price)}</span>
              <span className="ldist num">{formatPercent(level.distancePct)}</span>
              <Strength value={level.strength} />
            </div>
          ))}
          <div className="level-sources">
            {facts.levels.map((level) => (
              <div key={level.id} className="level-source-row">
                <span className="mono">{level.id}</span>
                <span>{level.sources.join(" · ")}</span>
                <span className="muted num">{level.touches} tests</span>
              </div>
            ))}
          </div>
          <p className="levels-note">{COPY.chart.levelsNote}</p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="scenario-heading">
        <div className="ctx-head">
          <h2 id="scenario-heading">Scenarios</h2>
          <div className="grow" />
          <Badge tone="accent">{COPY.chart.scenarioBadge}</Badge>
        </div>
        {facts.scenarios.map((scenario) => (
          <div className="scenario" key={scenario.title}>
            <div className="top">
              <h3>{scenario.title}</h3>
              <Badge tone={scenario.bias === "Constructive" ? "up" : scenario.bias === "Cautious" ? "down" : undefined}>
                {scenario.bias}
              </Badge>
            </div>
            <p><b>Trigger.</b> {scenario.trigger}</p>
            <p><b>Confirmation.</b> {scenario.confirmation}</p>
            <p className="inv">Invalidation · {scenario.invalidation}</p>
            <div className="evidence" style={{ marginTop: 8 }}>
              {scenario.evidenceIds.map((id) => (
                <span className="ev" key={id}>{id}</span>
              ))}
            </div>
          </div>
        ))}
        <div className="ctx-body">
          <p className="levels-note" style={{ marginTop: 0 }}>
            {COPY.chart.matches}{" "}
            Scenarios state a trigger, a confirmation, an invalidation, and the evidence they
            depend on. No targets, no probabilities, no advice.
          </p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="evidence-heading">
        <div className="ctx-head">
          <h2 id="evidence-heading">Evidence index</h2>
          <div className="grow" />
          <Badge>{facts.evidence.length} tags</Badge>
        </div>
        <div className="ctx-body">
          <div className="evidence">
            {facts.evidence.map((id) => <span className="ev" key={id}>{id}</span>)}
          </div>
          <p className="levels-note">{COPY.chart.evidenceNote}</p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="engine-heading">
        <div className="ctx-head">
          <h2 id="engine-heading">Analysis status</h2>
          <div className="grow" />
          <Badge>Preview</Badge>
        </div>
        <div className="ctx-body">
          <div className="engine-lock">
            <IconLock size={16} />
            <div>
              <h3>{COPY.chart.previewTitle}</h3>
              <p>{COPY.chart.preview}</p>
            </div>
          </div>
          <div className="kv"><span>Timeframe</span><b>{facts.timeframe}</b></div>
          <div className="kv"><span>ATR 14</span><b>{formatPrice(facts.atr)} · {facts.atrPct.toFixed(2)}%</b></div>
          <div className="kv"><span>ATR percentile</span><b>{facts.atrPercentile != null ? ordinal(facts.atrPercentile) : "—"}</b></div>
          <div className="kv"><span>RSI 14</span><b>{facts.rsi.toFixed(1)} · {facts.rsiLabel}</b></div>
          <div className="kv"><span>Relative volume</span><b>{facts.relVolume != null ? `${facts.relVolume.toFixed(2)}×` : "—"}</b></div>
          <div className="kv"><span>{facts.range.bars}-bar range</span><b>{facts.range.low.toFixed(2)} – {facts.range.high.toFixed(2)}</b></div>
        </div>
      </section>

      <p className="levels-note" style={{ display: "flex", gap: 7, alignItems: "flex-start" }}>
        <IconInfo size={13} />
        <span>{COPY.data.footnote} Research only; Ledgerline never places orders.</span>
      </p>
    </div>
  );
}