import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { chartFacts, framesFrom } from "../lib/chart-facts.mjs";
import { priceExtent, spacedLabels } from "../lib/chart-window.mjs";

const web = fileURLToPath(new URL("..", import.meta.url));

const engine = {
  status: "ok",
  facts: {
    trend: { label: "downtrend", votes: [false, true, false, false] },
    momentum: { rsi14: 47.8, rsiLabel: "Neutral" },
    volatility: { atr14: 3.4, atrPct: 1.81, atrPercentile: 22 },
    volume: { relative: null },
    range: { windowBars: 200, high: 245.44, low: 181.13 },
    structure: { label: "Expanding range", note: "n", pivots: [] },
    levels: [{ id: "LVL-1D-01" }],
  },
  regime: { status: "ok", label: "downtrend" },
  scenarios: [{ id: "SCN-01" }],
  evidenceIds: ["PX-1D"],
};

test("engine values pass through unchanged", () => {
  const facts = chartFacts("1D", engine);
  assert.equal(facts.structure.label, "Expanding range");
  assert.deepEqual(facts.levels, engine.facts.levels);
  assert.deepEqual(facts.scenarios, engine.scenarios);
  assert.deepEqual(facts.trend.passed, engine.facts.trend.votes);
  assert.equal(facts.trend.label, "Downtrend");
  assert.equal(facts.relVolume, null);
});

test("without engine output there are bars but no readings", () => {
  const response = { timeframe: "1D", bars: [{}], status: "ok", required: 260 };
  assert.equal(framesFrom([response], null)[0].facts, null);
  assert.equal(chartFacts("1D", { status: "insufficient_history" }), null);
  assert.equal(chartFacts("1D", { ...engine, regime: { status: "insufficient_evidence" } }).regime.label, null);
});

test("the browser holds no second analysis engine", () => {
  assert.ok(!existsSync(`${web}/lib/analysis.ts`));
  const sources = ["lib", "components"].flatMap((dir) =>
    readdirSync(`${web}/${dir}`).filter((name) => /\.(ts|tsx|mjs)$/.test(name) && !name.endsWith(".d.mts")).map((name) => readFileSync(`${web}/${dir}/${name}`, "utf8")),
  ).join("\n");
  assert.doesNotMatch(sources, /function (emaSeries|rsiLast|atrSeries|buildFacts|pivots|classifyStructure|buildLevels)\b/);
});

test("crowded level labels give way to the nearest level", () => {
  const rows = [{ id: "near", y: 100 }, { id: "close", y: 105 }, { id: "clear", y: 120 }, { id: "also-close", y: 111 }];
  assert.deepEqual([...spacedLabels(rows)], ["near", "clear"]);
});

test("the drawn range holds the averages as well as the bars", () => {
  assert.deepEqual(priceExtent([{ h: 190, l: 181 }], [null, 200], [180, 185]), [180, 200]);
  assert.deepEqual(priceExtent([{ h: 190, l: 181 }]), [181, 190]);
});
