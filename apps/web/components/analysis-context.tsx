import type { Facts } from "@/lib/analysis";
import { formatPrice, formatPercent } from "@/lib/format";
import { Badge } from "@/components/ui";
import { IconInfo, IconLock, IconCheck } from "@/components/icons";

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
    <span className="strength" role="img" aria-label={"Fixture strength " + value + " of 4"}>
      {[1, 2, 3, 4].map((tick) => (
        <span key={tick} className={tick <= value ? "tick on" : "tick"} />
      ))}
    </span>
  );
}

export function AnalysisContext({ facts, price, sym }: { facts: Facts; price: number; sym: string }) {
  const regimeTone = facts.regime.score >= 3 ? "up" : facts.regime.score <= 1 ? "down" : undefined;

  return (
    <div className="context">
      <section className="ctx-card" aria-labelledby="regime-heading">
        <div className="ctx-head">
          <h2 id="regime-heading">Regime</h2>
          <div className="grow" />
          <Badge tone={regimeTone} dot>{facts.regime.agreement}</Badge>
        </div>
        <div className="ctx-body">
          <div className="regime-row">
            <div className="big">{facts.regime.label}</div>
            <span className="badge warn">Fixture</span>
          </div>
          <ul className="check-list">
            {facts.regime.checks.map((check, index) => (
              <li key={check} className={facts.regime.passed[index] ? "pass" : undefined}>
                {facts.regime.passed[index] ? <IconCheck size={12} /> : <span className="no">·</span>}
                <span>{check}</span>
              </li>
            ))}
          </ul>
          <p className="levels-note">
            Deterministic count of four trend checks, plus a compression override at or below
            the 20th ATR percentile. The same rules run on the server when a report is generated.
          </p>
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
          <Badge>0–4 rubric</Badge>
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
          <p className="levels-note">
            Clustered within 0.35 ATR, scored by source count and tests in the last 60 bars.
            Prices are synthetic and distances are not trade recommendations.
          </p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="scenario-heading">
        <div className="ctx-head">
          <h2 id="scenario-heading">Scenarios</h2>
          <div className="grow" />
          <Badge tone="accent">Draft contract</Badge>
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
              {scenario.evidence.map((id) => (
                <span className="ev" key={id}>{id}</span>
              ))}
            </div>
          </div>
        ))}
        <div className="ctx-body">
          <p className="levels-note" style={{ marginTop: 0 }}>
            Scenarios state a trigger, a confirmation, an invalidation, and the evidence they
            depend on. No targets, no probabilities, no advice.
          </p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="evidence-heading">
        <div className="ctx-head">
          <h2 id="evidence-heading">Evidence index</h2>
          <div className="grow" />
          <Badge>{facts.evidence.length} ids</Badge>
        </div>
        <div className="ctx-body">
          <div className="evidence">
            {facts.evidence.map((id) => <span className="ev" key={id}>{id}</span>)}
          </div>
          <p className="levels-note">
            Every finished sentence must cite one of these ids. The validator rejects unknown
            ids and uncited numbers; the UI renders the citation, not the model's confidence.
          </p>
        </div>
      </section>

      <section className="ctx-card" aria-labelledby="engine-heading">
        <div className="ctx-head">
          <h2 id="engine-heading">Analysis status</h2>
          <div className="grow" />
          <Badge>Server-verified</Badge>
        </div>
        <div className="ctx-body">
          <div className="engine-lock">
            <IconLock size={16} />
            <div>
              <h3>This browser view is a preview</h3>
              <p>
                Generate an analysis to store a versioned report produced by the server engine.
                Only stored report facts, evidence ids, and hashes count as the record.
              </p>
            </div>
          </div>
          <div className="kv"><span>Timeframe</span><b>{facts.timeframe}</b></div>
          <div className="kv"><span>ATR 14</span><b>{formatPrice(facts.atr)} · {facts.atrPct.toFixed(2)}%</b></div>
          <div className="kv"><span>ATR percentile</span><b>{facts.atrPercentile}th</b></div>
          <div className="kv"><span>RSI 14</span><b>{facts.rsi.toFixed(1)} · {facts.rsiLabel}</b></div>
          <div className="kv"><span>Relative volume</span><b>{facts.relVolume.toFixed(2)}×</b></div>
          <div className="kv"><span>20-bar range</span><b>{facts.low20.toFixed(2)} – {facts.high20.toFixed(2)}</b></div>
        </div>
      </section>

      <p className="levels-note" style={{ display: "flex", gap: 7, alignItems: "flex-start" }}>
        <IconInfo size={13} />
        <span>
          {sym} at {formatPrice(price)} is a fixture quote. Every value here is synthetic.
          Research only; no order can be placed from this workspace.
        </span>
      </p>
    </div>
  );
}