"use client";

import { useEffect, useRef, useState, useTransition } from "react";

import { lookUpAtr, type AtrLookup } from "@/app/tools/risk-calculator/actions";
import { COPY } from "@/lib/copy";
import { formatPrice, formatTimestamp } from "@/lib/format";
import { atrStops, normalizeTicker, parseAmount, sizePosition } from "@/lib/position-size.mjs";
import { track } from "@/lib/track";

type Fields = { accountSize: string; riskValue: string; entry: string; stop: string; target: string; ticker: string };

const money = (value: number) => `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function RiskCalculator({ signedIn, initialTicker }: { signedIn: boolean; initialTicker: string }) {
  const [fields, setFields] = useState<Fields>({ accountSize: "", riskValue: "1", entry: "", stop: "", target: "", ticker: initialTicker });
  const [riskMode, setRiskMode] = useState<"percent" | "amount">("percent");
  const [direction, setDirection] = useState<"long" | "short">("long");
  const [atr, setAtr] = useState<AtrLookup | null>(null);
  const [looking, startLookup] = useTransition();
  const used = useRef(false);

  const ticker = normalizeTicker(fields.ticker);
  const target = fields.target.trim() === "" ? null : (parseAmount(fields.target) ?? -1);
  const outcome = sizePosition({
    accountSize: parseAmount(fields.accountSize),
    riskMode,
    riskValue: parseAmount(fields.riskValue),
    entry: parseAmount(fields.entry),
    stop: parseAmount(fields.stop),
    target,
    direction,
  });

  useEffect(() => {
    if (outcome.ok && !used.current) {
      used.current = true;
      track("calculator_used", { direction, hasTarget: target !== null, hasTicker: Boolean(ticker) });
    }
  }, [outcome.ok, direction, target, ticker]);

  const set = (name: keyof Fields) => (event: React.ChangeEvent<HTMLInputElement>) => {
    setFields((current) => ({ ...current, [name]: event.target.value }));
    if (name === "ticker") setAtr(null);
  };
  // Only complain about a field the reader has typed in.
  const error = (name: keyof Fields) => (!outcome.ok && fields[name].trim() !== "" ? outcome.errors[name] : undefined);

  const field = (name: keyof Fields, label: string, placeholder: string, mode: "decimal" | "text" = "decimal") => (
    <div className="calc-field">
      <label htmlFor={`calc-${name}`}>{label}</label>
      <input
        id={`calc-${name}`}
        name={name}
        inputMode={mode}
        autoComplete="off"
        placeholder={placeholder}
        value={fields[name]}
        onChange={set(name)}
        aria-invalid={error(name) ? true : undefined}
        aria-describedby={error(name) ? `calc-${name}-error` : undefined}
      />
      {error(name) ? <p className="calc-error" id={`calc-${name}-error`} role="alert">{error(name)}</p> : null}
    </div>
  );

  const next = ticker ? `/analysis/${ticker}` : "/";
  const entry = parseAmount(fields.entry);
  const presets = atr?.status === "ok" ? atrStops(entry ?? atr.last, atr.atr, direction) : [];

  return (
    <div className="calc-grid">
      <form className="calc-card" aria-label={COPY.calculator.title} onSubmit={(event) => event.preventDefault()}>
        <div className="calc-toggle" role="group" aria-label="Direction">
          {(["long", "short"] as const).map((item) => (
            <button key={item} type="button" aria-pressed={direction === item} onClick={() => setDirection(item)}>
              {item === "long" ? "Long" : "Short"}
            </button>
          ))}
        </div>
        {field("accountSize", "Account size ($)", "10000")}
        <div className="calc-toggle" role="group" aria-label="Risk measured as">
          {(["percent", "amount"] as const).map((item) => (
            <button key={item} type="button" aria-pressed={riskMode === item} onClick={() => setRiskMode(item)}>
              {item === "percent" ? "Risk %" : "Risk $"}
            </button>
          ))}
        </div>
        {field("riskValue", riskMode === "percent" ? "Risk per trade (%)" : "Risk per trade ($)", riskMode === "percent" ? "1" : "100")}
        <div className="calc-pair">
          {field("entry", "Entry price ($)", "100.00")}
          {field("stop", "Stop price ($)", direction === "long" ? "95.00" : "105.00")}
        </div>
        <div className="calc-pair">
          {field("target", "Target ($, optional)", "")}
          {field("ticker", "Ticker (optional)", "AAPL", "text")}
        </div>
        {ticker ? (
          <div className="calc-atr">
            {!signedIn ? (
              <p>
                <a href={`/sign-up?next=${encodeURIComponent(`/tools/risk-calculator?ticker=${ticker}`)}`}>{COPY.calculator.atrSignedOut(ticker)}</a>
              </p>
            ) : (
              <>
                <button type="button" className="btn btn-sm" disabled={looking} onClick={() => startLookup(async () => setAtr(await lookUpAtr(ticker)))}>
                  {looking ? "Looking up…" : `Show daily ATR for ${ticker}`}
                </button>
                {atr?.status === "unavailable" ? <p role="status">{COPY.calculator.atrUnknown}</p> : null}
                {atr?.status === "ok" ? (
                  <div role="status">
                    <p>
                      ATR(14) on the daily chart = <b className="num">{formatPrice(atr.atr)}</b>
                      <span className="calc-source">{atr.evidenceId} · as of {formatTimestamp(atr.asOf)}</span>
                    </p>
                    <div className="calc-presets">
                      {presets.map((preset) => (
                        <button
                          key={preset.multiple}
                          type="button"
                          className="chip"
                          onClick={() => setFields((current) => ({ ...current, entry: current.entry || atr.last.toFixed(2), stop: preset.stop.toFixed(2) }))}
                        >
                          {preset.multiple}× ATR · {formatPrice(preset.stop)}
                        </button>
                      ))}
                    </div>
                    <p className="calc-source">{COPY.calculator.atrNote}</p>
                  </div>
                ) : null}
              </>
            )}
          </div>
        ) : null}
      </form>

      <section className="calc-card calc-result" aria-labelledby="calc-result-heading" aria-live="polite">
        <h2 id="calc-result-heading">Position size</h2>
        {outcome.ok ? (
          <>
            <p className="calc-shares"><span className="num">{outcome.result.shares.toLocaleString("en-US")}</span> {outcome.result.shares === 1 ? "share" : "shares"}</p>
            <dl>
              <div><dt>Dollar risk at the stop</dt><dd className="num">{money(outcome.result.riskAmount)}</dd></div>
              <div><dt>Risk budget</dt><dd className="num">{money(outcome.result.riskBudget)} · {outcome.result.riskPercent.toFixed(2)}%</dd></div>
              <div><dt>Position value</dt><dd className="num">{money(outcome.result.positionValue)}</dd></div>
              <div><dt>Share of account</dt><dd className="num">{outcome.result.accountPercent.toFixed(1)}%</dd></div>
              {outcome.result.rMultiple !== null ? (
                <div><dt>Risk to reward</dt><dd className="num">1 : {outcome.result.rMultiple.toFixed(2)} ({outcome.result.rMultiple.toFixed(2)}R · {money(outcome.result.reward ?? 0)})</dd></div>
              ) : null}
            </dl>
            {outcome.warnings.map((warning) => <p key={warning} className="calc-warning" role="alert">{warning}</p>)}
          </>
        ) : (
          <p className="calc-empty">{COPY.calculator.empty}</p>
        )}
        <a
          className="btn btn-primary calc-cta"
          href={signedIn ? next : `/sign-up?next=${encodeURIComponent(next)}`}
          onClick={() => track("calculator_cta_clicked", { ticker: ticker || null, signedIn })}
        >
          {ticker ? COPY.calculator.ctaTicker(ticker) : COPY.calculator.ctaGeneric} →
        </a>
        <p className="calc-source">{COPY.calculator.ctaNote}</p>
      </section>
    </div>
  );
}
