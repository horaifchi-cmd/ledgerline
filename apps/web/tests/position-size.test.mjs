import test from "node:test";
import assert from "node:assert/strict";

import { atrStops, normalizeTicker, parseAmount, sizePosition } from "../lib/position-size.mjs";
import { checkSummary } from "../lib/checks.mjs";
import { ordinal } from "../lib/ordinal.mjs";

const base = { accountSize: 10_000, riskMode: "percent", riskValue: 1, entry: 100, stop: 95 };

test("a long position: dollar risk, whole shares, value and share of account", () => {
  const { ok, result, warnings } = sizePosition({ ...base, target: 115 });
  assert.ok(ok);
  assert.deepEqual([result.riskBudget, result.shares, result.positionValue, result.riskAmount, result.accountPercent], [100, 20, 2000, 100, 20]);
  assert.equal(result.rMultiple, 3);
  assert.equal(result.reward, 300);
  assert.deepEqual(warnings, []);
});

test("shares are rounded down, never up, and binary noise doesn't lose a share", () => {
  assert.equal(sizePosition({ ...base, stop: 93 }).result.shares, 14);
  assert.equal(sizePosition({ ...base, riskMode: "amount", riskValue: 99.99 }).result.shares, 19);
  assert.equal(sizePosition({ ...base, riskMode: "amount", riskValue: 0.3, entry: 1.1, stop: 1.0 }).result.shares, 3);
});

test("a short position needs the stop above and the target below", () => {
  assert.equal(sizePosition({ ...base, direction: "short", stop: 105, target: 90 }).result.rMultiple, 2);
  assert.match(sizePosition({ ...base, direction: "short" }).errors.stop, /above the entry/);
  assert.match(sizePosition({ ...base, direction: "short", stop: 105, target: 110 }).errors.target, /below the entry/);
  assert.match(sizePosition({ ...base, stop: 105 }).errors.stop, /below the entry/);
});

test("stop equal to entry, and zero, negative or missing inputs", () => {
  assert.match(sizePosition({ ...base, stop: 100 }).errors.stop, /equal/);
  for (const bad of [0, -5, null, Number.NaN, Infinity]) {
    for (const name of ["accountSize", "riskValue", "entry", "stop"]) {
      const outcome = sizePosition({ ...base, [name]: bad });
      assert.ok(!outcome.ok && outcome.errors[name], `${name}=${bad}`);
    }
  }
  assert.ok(sizePosition({ ...base, riskValue: 101 }).errors.riskValue);
  assert.ok(sizePosition({ ...base, target: -1 }).errors.target);
});

test("warnings for oversize, more than 2% risk, and no whole share", () => {
  const big = sizePosition({ ...base, stop: 99.5 });
  assert.equal(big.result.positionValue, 20_000);
  assert.match(big.warnings.join(" "), /more than the account/);
  assert.match(sizePosition({ ...base, riskValue: 2.5 }).warnings.join(" "), /more than 2%/);
  assert.deepEqual(sizePosition({ ...base, riskValue: 2 }).warnings, []);
  const none = sizePosition({ ...base, riskMode: "amount", riskValue: 3 });
  assert.equal(none.result.shares, 0);
  assert.match(none.warnings[0], /no whole share/);
});

test("input parsing, ATR stops and tickers", () => {
  assert.equal(parseAmount("$10,000.50"), 10000.5);
  for (const bad of ["", "abc", "1e9", "--2", "1.2.3"]) assert.equal(parseAmount(bad), null, bad);
  assert.deepEqual(atrStops(100, 3.4).map((row) => row.stop), [96.6, 94.9, 93.2]);
  assert.deepEqual(atrStops(100, 3.4, "short").map((row) => row.stop), [103.4, 105.1, 106.8]);
  assert.deepEqual(atrStops(5, 4).map((row) => row.stop), [1]);
  assert.equal(normalizeTicker(" nvda "), "NVDA");
  assert.equal(normalizeTicker("<x>"), "");
});

test("the check count always matches the marks", () => {
  assert.equal(checkSummary([false, false, false, false]), "0 of 4 checks passed");
  assert.equal(checkSummary([true, false, false, false]), "1 of 4 checks passed");
});

test("ordinals", () => {
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 52, 93, 100].map(ordinal), ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "52nd", "93rd", "100th"]);
});
