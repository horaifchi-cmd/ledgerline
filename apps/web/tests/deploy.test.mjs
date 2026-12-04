import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { apiTimeout } from "../lib/api-timeout.mjs";
import { clientIpHeaders } from "../lib/client-ip.mjs";

const root = fileURLToPath(new URL("../../..", import.meta.url));

test("waits can be lengthened for a sleeping host, never shortened", () => {
  assert.equal(apiTimeout(6000, {}), 6000);
  assert.equal(apiTimeout(6000, { API_TIMEOUT_MS: "75000" }), 75000);
  for (const bad of ["10", "abc", "9999999", ""]) assert.equal(apiTimeout(6000, { API_TIMEOUT_MS: bad }), 6000, bad);
});

test("the visitor address can sit further back in the chain", () => {
  const chain = "203.0.113.5, 10.0.0.1";
  assert.equal(clientIpHeaders(chain, "s", "1")["x-ledgerline-client-ip"], "10.0.0.1");
  assert.equal(clientIpHeaders(chain, "s", "2")["x-ledgerline-client-ip"], "203.0.113.5");
  assert.equal(clientIpHeaders("203.0.113.5", "s", "3")["x-ledgerline-client-ip"], "203.0.113.5");
});

test("the production banner says it plainly", () => {
  const copy = readFileSync(`${root}/apps/web/lib/copy.ts`, "utf8");
  assert.match(copy, /bannerTitle: "Beta ·"/);
  assert.match(copy, /banner: "prices are demo data, not live market data"/);
});

test("the blueprint holds no secret values and keeps the demo off", () => {
  const blueprint = readFileSync(`${root}/render.yaml`, "utf8");
  for (const key of ["DATABASE_URL", "AI_API_KEY", "RESEND_API_KEY", "GOOGLE_CLIENT_SECRET"]) {
    assert.match(blueprint, new RegExp(`key: ${key}\\n\\s+sync: false`), key);
  }
  assert.match(blueprint, /key: SESSION_SECRET\n\s+generateValue: true/);
  assert.match(blueprint, /key: DEMO_MODE\n\s+value: "false"/);
  assert.match(blueprint, /key: EMAIL_PROVIDER\n\s+value: resend/);
});
