import test from "node:test";
import assert from "node:assert/strict";
import { EARLY_CLOSES, NYSE_HOLIDAYS, etParts, marketStatus } from "../lib/market-clock.mjs";

function statusAt(iso) {
  return marketStatus(new Date(iso));
}

test("ET parts report the New York date, not UTC", () => {
  const parts = etParts(new Date("2026-12-04T02:30:00Z"));
  assert.equal(parts.date, "2026-12-03");
  assert.equal(parts.display, "21:30");
  assert.equal(parts.weekday, "Thu");
});

test("regular session opens at 09:30 ET and closes at 16:00 ET", () => {
  assert.equal(statusAt("2026-12-04T14:29:00Z").status, "premarket");
  assert.equal(statusAt("2026-12-04T14:30:00Z").status, "open");
  assert.equal(statusAt("2026-12-04T20:59:00Z").status, "open");
  assert.equal(statusAt("2026-12-04T21:00:00Z").status, "afterhours");
});

test("weekends and NYSE holidays are closed", () => {
  assert.equal(statusAt("2026-12-05T17:00:00Z").status, "weekend");
  assert.equal(statusAt("2026-12-25T17:00:00Z").status, "holiday");
  assert.ok(NYSE_HOLIDAYS.has("2026-01-19"));
  assert.ok(NYSE_HOLIDAYS.has("2027-12-24"), "Christmas 2027 is observed on Friday the 24th");
  assert.ok(!EARLY_CLOSES.has("2027-12-24"), "an observed holiday is not also an early close");
});

test("early closes end the regular session at 13:00 ET", () => {
  assert.ok(EARLY_CLOSES.has("2026-11-27"));
  assert.equal(statusAt("2026-11-27T18:00:00Z").status, "afterhours");
  assert.equal(statusAt("2026-11-27T17:59:00Z").status, "open");
});

test("the calendar declares its coverage window", () => {
  assert.equal(statusAt("2026-12-04T15:00:00Z").calendarCovered, true);
  assert.equal(statusAt("2028-06-01T15:00:00Z").calendarCovered, false);
});

test("overnight is closed, not after hours", () => {
  assert.equal(statusAt("2026-12-04T03:00:00Z").status, "closed");
  assert.equal(statusAt("2026-12-04T03:00:00Z").detail, "Overnight");
});