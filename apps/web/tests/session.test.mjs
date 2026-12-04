import test from "node:test";
import assert from "node:assert/strict";
import {
  SESSION_MAX_AGE_SECONDS,
  createSessionToken,
  readSessionToken,
  sessionSecret,
} from "../lib/session-token.mjs";

const SECRET = "a".repeat(64);
const NOW = Date.UTC(2026, 11, 3, 20, 0, 0);
const SESSION = {
  userId: "usr_demo",
  email: "demo@ledgerline.local",
  plan: "pro",
  issuedAt: Math.floor(NOW / 1000),
};

test("a token round-trips and preserves the payload", () => {
  const token = createSessionToken(SESSION, SECRET);
  assert.equal(token.split(".").length, 2);
  assert.deepEqual(readSessionToken(token, SECRET, NOW), SESSION);
});

test("a tampered signature is rejected", () => {
  const token = createSessionToken(SESSION, SECRET);
  const tampered = token.slice(0, -1) + (token.endsWith("A") ? "B" : "A");
  assert.equal(readSessionToken(tampered, SECRET, NOW), null);
});

test("a token signed with another secret is rejected", () => {
  const token = createSessionToken(SESSION, SECRET);
  assert.equal(readSessionToken(token, "b".repeat(64), NOW), null);
});

test("a token older than seven days is rejected", () => {
  const token = createSessionToken(SESSION, SECRET);
  const tooLate = NOW + (SESSION_MAX_AGE_SECONDS + 1) * 1000;
  assert.equal(readSessionToken(token, SECRET, tooLate), null);
  const justInside = NOW + (SESSION_MAX_AGE_SECONDS - 1) * 1000;
  assert.deepEqual(readSessionToken(token, SECRET, justInside), SESSION);
});

test("malformed tokens and payloads are rejected", () => {
  assert.equal(readSessionToken("", SECRET, NOW), null);
  assert.equal(readSessionToken("one", SECRET, NOW), null);
  assert.equal(readSessionToken("a.b.c", SECRET, NOW), null);
  const [payload] = createSessionToken(SESSION, SECRET).split(".");
  const forged = Buffer.from(JSON.stringify({ ...SESSION, plan: "enterprise" })).toString("base64url");
  assert.notEqual(forged, payload);
  assert.equal(readSessionToken(forged + ".x", SECRET, NOW), null);
});

test("the secret must be at least 32 characters and sessions are validated", () => {
  assert.throws(() => sessionSecret({ SESSION_SECRET: "short" }), /at least 32/);
  assert.throws(() => sessionSecret({}), /at least 32/);
  assert.throws(() => createSessionToken({ ...SESSION, plan: "enterprise" }, SECRET), /invalid session/);
});
