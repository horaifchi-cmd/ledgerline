/**
 * Position size from a risk budget. Ported rules from audit-src/trader-budget/size.py:
 * whole shares are floored (with a tolerance for binary rounding), and nothing is
 * ever rounded up into money or risk the reader did not choose.
 */
const EPS = 1e-9;
export const RISK_WARNING_PERCENT = 2;
export const ATR_MULTIPLES = [1, 1.5, 2];

export function parseAmount(text) {
  const clean = String(text ?? "").replace(/[$,\s]/g, "");
  if (!/^\d*\.?\d+$|^\d+\.$|^-\d*\.?\d+$/.test(clean)) return null;
  const value = Number(clean);
  return Number.isFinite(value) ? value : null;
}

/** @returns {{ok:false, errors:Record<string,string>} | {ok:true, result:object, warnings:string[]}} */
export function sizePosition({ accountSize, riskMode, riskValue, entry, stop, target = null, direction = "long" }) {
  const errors = {};
  const positive = (value) => typeof value === "number" && Number.isFinite(value) && value > 0;
  if (!positive(accountSize)) errors.accountSize = "Enter an account size above zero.";
  if (!positive(riskValue)) errors.riskValue = "Enter a risk above zero.";
  else if (riskMode === "percent" && riskValue > 100) errors.riskValue = "Risk can't be more than 100%.";
  if (!positive(entry)) errors.entry = "Enter an entry price above zero.";
  if (!positive(stop)) errors.stop = "Enter a stop price above zero.";
  const long = direction !== "short";
  if (!errors.entry && !errors.stop) {
    if (Math.abs(entry - stop) < EPS) errors.stop = "The stop can't equal the entry.";
    else if (long && stop > entry) errors.stop = "For a long position the stop goes below the entry.";
    else if (!long && stop < entry) errors.stop = "For a short position the stop goes above the entry.";
  }
  if (target !== null && target !== undefined) {
    if (!positive(target)) errors.target = "Enter a target price above zero, or leave it empty.";
    else if (!errors.entry && (long ? target <= entry : target >= entry)) {
      errors.target = long ? "For a long position the target goes above the entry." : "For a short position the target goes below the entry.";
    }
  }
  if (Object.keys(errors).length) return { ok: false, errors };

  const riskBudget = riskMode === "percent" ? (accountSize * riskValue) / 100 : riskValue;
  const perShareRisk = Math.abs(entry - stop);
  const shares = Math.floor(riskBudget / perShareRisk + EPS);
  const positionValue = shares * entry;
  const riskAmount = shares * perShareRisk;
  const riskPercent = (riskBudget / accountSize) * 100;
  const rMultiple = target === null || target === undefined ? null : Math.abs(target - entry) / perShareRisk;
  const warnings = [];
  if (shares === 0) warnings.push("The risk is smaller than one share's risk, so no whole share fits.");
  if (positionValue > accountSize + EPS) warnings.push("The position costs more than the account. It would need borrowed money.");
  if (riskPercent > RISK_WARNING_PERCENT + EPS) warnings.push("This risks more than 2% of the account on one trade.");
  return {
    ok: true,
    warnings,
    result: {
      riskBudget,
      riskAmount,
      riskPercent,
      perShareRisk,
      shares,
      positionValue,
      accountPercent: (positionValue / accountSize) * 100,
      rMultiple,
      reward: rMultiple === null ? null : shares * Math.abs(target - entry),
    },
  };
}

/** Stop prices a multiple of ATR away from the entry, on the losing side. */
export function atrStops(entry, atr, direction = "long") {
  if (!(entry > 0) || !(atr > 0)) return [];
  return ATR_MULTIPLES.map((multiple) => ({ multiple, stop: Math.round((entry + (direction === "short" ? 1 : -1) * multiple * atr) * 100) / 100 }))
    .filter((row) => row.stop > 0);
}

export function normalizeTicker(text) {
  const clean = String(text ?? "").trim().toUpperCase();
  return /^[A-Z][A-Z0-9.\-]{0,9}$/.test(clean) ? clean : "";
}
