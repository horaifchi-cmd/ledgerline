import { createHmac, timingSafeEqual } from "node:crypto";

export const SESSION_COOKIE = "mi_session";
export const SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7;

const PLANS = new Set(["free", "pro", "elite"]);

export function sessionSecret(env = process.env) {
  const value = env.SESSION_SECRET;
  if (!value || value.length < 32) {
    throw new Error("SESSION_SECRET must be set to at least 32 characters");
  }
  return value;
}

function sign(payload, secret) {
  return createHmac("sha256", secret).update(payload).digest("base64url");
}

function isSession(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    typeof value.userId === "string" &&
    typeof value.email === "string" &&
    PLANS.has(value.plan) &&
    Number.isFinite(value.issuedAt)
  );
}

/**
 * M1 scope: an opaque, signed session. Real identity (Supabase Auth / Auth.js)
 * replaces this in M1.5 before any deployment that touches production data.
 * No password or email is collected by this module.
 */
export function createSessionToken(session, secret = sessionSecret()) {
  if (!isSession(session)) throw new Error("invalid session payload");
  const payload = Buffer.from(JSON.stringify(session)).toString("base64url");
  return payload + "." + sign(payload, secret);
}

export function readSessionToken(token, secret = sessionSecret(), now = Date.now()) {
  if (!token) return null;
  const [payload, signature, extra] = token.split(".");
  if (!payload || !signature || extra) return null;

  const expected = sign(payload, secret);
  const a = Buffer.from(signature);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) return null;

  try {
    const session = JSON.parse(Buffer.from(payload, "base64url").toString());
    if (!isSession(session)) return null;
    const ageSeconds = now / 1000 - session.issuedAt;
    if (!Number.isFinite(ageSeconds) || ageSeconds > SESSION_MAX_AGE_SECONDS) return null;
    return session;
  } catch {
    return null;
  }
}
