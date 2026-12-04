import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { safeNext } from "../lib/safe-next.mjs";
import { isPublicPath } from "../lib/public-paths.mjs";
import { ERRORS } from "../lib/sign-in-copy.mjs";
import { clientIpHeaders } from "../lib/client-ip.mjs";

const web = fileURLToPath(new URL("..", import.meta.url));
const out = `${web}/.test-build`;
let SignInView;

before(async () => {
  mkdirSync(`${out}/components`, { recursive: true });
  const source = readFileSync(`${web}/components/sign-in-view.tsx`, "utf8");
  const compiled = ts.transpileModule(source, {
    compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  writeFileSync(`${out}/components/view.mjs`, compiled.replace("../lib/", "../../lib/"));
  ({ SignInView } = await import(pathToFileURL(`${out}/components/view.mjs`).href));
});
after(() => rmSync(out, { recursive: true, force: true }));

const render = (props = {}) =>
  renderToStaticMarkup(
    React.createElement(SignInView, {
      nextPath: "/", state: { status: "idle" }, urlError: null, demo: false, google: false, localDelivery: false, demoPending: false, pending: false, ...props,
    }),
  ).replaceAll("&#x27;", "'");

test("next stays on this site", () => {
  for (const bad of [undefined, "", "https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)", "/\t/evil.example", "/ x", "/..//evil.example", "/sign-in?next=/", "/v1/auth/sign-out"]) {
    assert.equal(safeNext(bad), "/", String(bad));
  }
  assert.equal(safeNext("/analysis/AAPL?timeframe=1D"), "/analysis/AAPL?timeframe=1D");
  assert.equal(safeNext(["/history", "//evil.example"]), "/history");
});

test("only the sign-in surface is public", () => {
  for (const path of ["/sign-in", "/sign-up", "/terms", "/privacy", "/v1/auth/google/callback", "/tools/risk-calculator", "/tools/risk-calculator/opengraph-image"]) assert.ok(isPublicPath(path), path);
  for (const path of ["/", "/settings", "/analyses", "/sign-in-x", "/v1/me", "/tools", "/tools/risk-calculator-x"]) assert.ok(!isPublicPath(path), path);
});

test("with Google set up, the page offers it and an email code", () => {
  const html = render({ nextPath: "/history", google: true });
  assert.match(html, /Continue with Google/);
  assert.match(html, /href="\/v1\/auth\/google\/start\?next=%2Fhistory"/);
  assert.match(html, /<label[^>]*for="email"/);
  assert.match(html, /Email me a sign-in code/);
  assert.match(html, /not investment advice/);
  assert.match(html, /href="\/terms"/);
  assert.doesNotMatch(html, /Try the demo/);
});

test("without Google the button is hidden and a direct visit gets a calm notice", () => {
  assert.doesNotMatch(render(), /Continue with Google|auth\/google/);
  const html = render({ urlError: "google_unavailable" });
  assert.match(html, /Google sign-in isn't set up yet/);
  assert.match(html, /role="status"/);
  assert.doesNotMatch(html, /role="alert"/);
});

test("the sent state", () => {
  const sent = { status: "sent", email: "a@b.co", minutes: 15 };
  const html = render({ state: sent });
  assert.match(html, /Check your inbox\. The code expires in .*15.* minutes\./s);
  assert.match(html, /autoComplete="one-time-code"/i);
  assert.match(html, /Verify and sign in/);
  assert.match(html, /Use a different email/);
  assert.doesNotMatch(html, /server window/);
  assert.match(render({ state: sent, localDelivery: true }), /code is printed in the server window/);
  assert.ok(render({ state: sent, codeState: { error: "code_invalid" } }).includes(ERRORS.code_invalid));
});

test("the sign-in surface never promises a link", () => {
  const text = [
    "app/sign-in/page.tsx", "app/sign-in/actions.ts", "components/sign-in-view.tsx", "lib/sign-in-copy.mjs",
  ].map((file) => readFileSync(`${web}/${file}`, "utf8")).join("\n");
  assert.doesNotMatch(text, /sign-in link|magic/i);
});

test("every error state has friendly copy", () => {
  for (const [code, message] of Object.entries(ERRORS)) {
    const html = render({ urlError: code });
    assert.ok(html.includes(message), code);
    assert.doesNotMatch(message, /OAuth|token|cookie|HTTP|\bAPI\b/i);
  }
  assert.ok(render({ urlError: "<script>" }).includes(ERRORS.unavailable));
  assert.ok(render({ state: { status: "error", code: "rate_limited", email: "a@b.co" } }).includes(ERRORS.rate_limited));
});

test("the demo link only appears in demo mode", () => {
  assert.match(render({ demo: true }), /Try the demo/);
});

test("developer wording is gone from the page", () => {
  const text = ["app/sign-in/page.tsx", "components/sign-in-view.tsx"].map((file) => readFileSync(`${web}/${file}`, "utf8")).join("\n");
  assert.doesNotMatch(text, /D3\b|HttpOnly|fixture|identity is an open decision/i);
});

test("a forwarded address is vouched for", () => {
  assert.deepEqual(clientIpHeaders(null, "s"), {});
  assert.equal(clientIpHeaders("1.1.1.1, 2.2.2.2", "s")["x-ledgerline-client-ip"], "2.2.2.2");
});

test("the billing page keeps to the dark workspace", () => {
  const page = readFileSync(`${web}/app/(app)/settings/billing/page.tsx`, "utf8");
  assert.doesNotMatch(page, /surface-light|className="panel section"/);
});

test("the Generate row has labelled fields and its own layout", () => {
  const form = readFileSync(`${web}/components/chart-panel.tsx`, "utf8");
  const css = readFileSync(`${web}/app/globals.css`, "utf8");
  assert.match(form, /<label className="generate-field">/);
  for (const rule of [".generate-form {", ".generate-field {", "@media (max-width: 600px)"]) assert.ok(css.includes(rule), rule);
});
