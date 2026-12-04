/**
 * Pure viewport math for the candlestick chart.
 *
 * @typedef {"in" | "out"} ZoomDirection
 * @typedef {1 | -1} PanDirection
 */

export const MIN_WINDOW = 30;
export const DEFAULT_WINDOW = 120;
/** Fewer bars on a phone, so each candle stays legible. */
export const COMPACT_WINDOW = 45;
export const COMPACT_WIDTH = 600;

/**
 * Clamp a requested window to the stored series.
 * @param {number} start
 * @param {number} requestedSize
 * @param {number} total
 */
export function windowBounds(start, requestedSize, total) {
  const available = Math.max(0, Math.floor(total));
  const size = Math.max(1, Math.min(Math.floor(requestedSize), available || 1));
  const maxStart = Math.max(0, available - size);
  const safeStart = Math.max(0, Math.min(Math.floor(start), maxStart));
  return { start: safeStart, size, maxStart };
}

/**
 * Zoom around the centre of the visible window.
 * @param {{ start: number, size: number, total: number, direction: ZoomDirection }} input
 */
export function zoomWindow({ start, size, total, direction }) {
  const bounds = windowBounds(start, size, total);
  const available = Math.max(0, Math.floor(total));
  const lower = Math.min(MIN_WINDOW, Math.max(1, available));
  const factor = direction === "in" ? 0.7 : 1.4;
  const nextSize = Math.max(
    lower,
    Math.min(Math.max(1, available), Math.round(bounds.size * factor)),
  );
  const nextStart = Math.max(
    0,
    Math.min(
      available - nextSize,
      bounds.start + Math.floor((bounds.size - nextSize) / 2),
    ),
  );
  return { start: nextStart, size: nextSize };
}

/**
 * Move by half a window, clamped to the stored series.
 * @param {{ start: number, size: number, total: number, direction: PanDirection }} input
 */
export function panWindow({ start, size, total, direction }) {
  const bounds = windowBounds(start, size, total);
  const step = Math.max(1, Math.round(bounds.size / 2));
  return {
    start: Math.max(0, Math.min(bounds.maxStart, bounds.start + direction * step)),
    size: bounds.size,
  };
}
