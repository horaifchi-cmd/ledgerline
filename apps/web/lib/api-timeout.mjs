/**
 * How long to wait for the API. A host that sleeps idle services needs longer
 * than a local one: set API_TIMEOUT_MS there.
 */
export function apiTimeout(fallbackMs, env = process.env) {
  const configured = Number(env.API_TIMEOUT_MS);
  return Number.isFinite(configured) && configured > fallbackMs && configured <= 240_000 ? configured : fallbackMs;
}
