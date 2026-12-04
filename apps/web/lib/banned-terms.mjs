/** Developer wording that must never appear on a page a reader sees. */
export const BANNED_TERMS = [
  /fixture/i,
  /interface development/i,
  /PostgreSQL/i,
  /\bSQL\b/,
  /append-only/i,
  /ledger endpoint/i,
  /\breservations?\b/i,
  /\bM[0-9](\.[0-9])?\b/,
  /\bD(1[01]|[1-9])\b/,
  /HttpOnly/i,
  /seven-day lifetime/i,
  /deterministic/i,
  /no model call/i,
  /no model provider is configured/i,
  /intentionally not exposed/i,
  /server bars/i,
];
