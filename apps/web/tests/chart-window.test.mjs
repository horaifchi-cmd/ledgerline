import assert from "node:assert/strict";
import test from "node:test";

import {
  DEFAULT_WINDOW,
  MIN_WINDOW,
  panWindow,
  windowBounds,
  zoomWindow,
} from "../lib/chart-window.mjs";

test("window bounds clamp size and start to the stored series", () => {
  assert.deepEqual(windowBounds(0, 120, 300), { start: 0, size: 120, maxStart: 180 });
  assert.deepEqual(windowBounds(999, 120, 300), { start: 180, size: 120, maxStart: 180 });
  assert.deepEqual(windowBounds(10, 999, 300), { start: 0, size: 300, maxStart: 0 });
  assert.deepEqual(windowBounds(10, 120, 80), { start: 0, size: 80, maxStart: 0 });
  assert.deepEqual(windowBounds(0, 120, 0), { start: 0, size: 1, maxStart: 0 });
});

test("zoom in keeps the window centred and never drops below the floor", () => {
  const zoomed = zoomWindow({ start: 40, size: 100, total: 300, direction: "in" });
  assert.deepEqual(zoomed, { start: 55, size: 70 });
  assert.equal(
    zoomWindow({ start: 0, size: MIN_WINDOW, total: 300, direction: "in" }).size,
    MIN_WINDOW,
  );
  assert.equal(
    zoomWindow({ start: 0, size: 200, total: 12, direction: "in" }).size,
    12,
  );
});

test("zoom out grows the window and clamps at the stored series", () => {
  assert.deepEqual(
    zoomWindow({ start: 40, size: 100, total: 300, direction: "out" }),
    { start: 20, size: 140 },
  );
  assert.deepEqual(
    zoomWindow({ start: 20, size: 280, total: 300, direction: "out" }),
    { start: 0, size: 300 },
  );
  assert.equal(DEFAULT_WINDOW, 120);
});

test("pan moves by half a window and stops at both edges", () => {
  assert.deepEqual(panWindow({ start: 100, size: 120, total: 300, direction: 1 }), {
    start: 160,
    size: 120,
  });
  assert.deepEqual(panWindow({ start: 100, size: 120, total: 300, direction: -1 }), {
    start: 40,
    size: 120,
  });
  assert.equal(panWindow({ start: 0, size: 120, total: 300, direction: -1 }).start, 0);
  assert.equal(panWindow({ start: 180, size: 120, total: 300, direction: 1 }).start, 180);
  assert.equal(panWindow({ start: 0, size: 500, total: 200, direction: 1 }).start, 0);
});
