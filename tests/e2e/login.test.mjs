// End to end: ask for a code on the sign-in page, type the code the API prints,
// land on Home signed in, then sign out. Needs a built web app and a database
// prepared with `python -m app.seed_dev`.
//
//   npm run build && npm run test:e2e
import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { BANNED_TERMS } from "../../apps/web/lib/banned-terms.mjs";

const root = fileURLToPath(new URL("../..", import.meta.url));
const venv = `${root}/apps/api/.venv/bin/python`;
const python = process.env.E2E_PYTHON ?? (existsSync(venv) ? venv : "python");
const API = "http://127.0.0.1:8011";
const WEB = "http://127.0.0.1:3011";
const secret = "e2e-only-session-secret-which-is-long-enough-000000";
const shared = { LEGAL_CONTACT_EMAIL: "privacy@ledgerline.test", SESSION_SECRET: secret, DEMO_MODE: "false", GOOGLE_CLIENT_ID: "", GOOGLE_CLIENT_SECRET: "", APP_URL: WEB, API_URL: API };
const children = [];
let apiLog = "";

function start(command, args, cwd, env, onData) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: ["ignore", "pipe", "pipe"], detached: true });
  child.stdout.on("data", (chunk) => onData?.(String(chunk)));
  child.stderr.on("data", (chunk) => onData?.(String(chunk)));
  children.push(child);
}

async function until(check, label) {
  const deadline = Date.now() + 60_000;
  while (Date.now() < deadline) {
    const value = await check().catch(() => null);
    if (value) return value;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`timed out waiting for ${label}`);
}

before(async () => {
  start(python, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011"], `${root}/apps/api`,
    { ...shared, EMAIL_PROVIDER: "console", ENV_FILE: "", AI_PROVIDER: "none", PYTHONUNBUFFERED: "1",
      DATABASE_URL: process.env.TEST_DATABASE_URL ?? process.env.DATABASE_URL ?? "postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline_test" },
    (text) => { apiLog += text; });
  start(process.execPath, [`${root}/apps/web/node_modules/next/dist/bin/next`, "start", "--port", "3011", "--hostname", "127.0.0.1"], `${root}/apps/web`, shared);
  await until(async () => (await fetch(`${API}/v1/health`)).ok, "the API");
  await until(async () => (await fetch(`${WEB}/sign-in`)).ok, "the web app");
});

after(() => {
  for (const child of children) {
    try { process.kill(-child.pid); } catch {}
  }
});

const unescape = (text) => text.replaceAll("&quot;", '"').replaceAll("&#x27;", "'").replaceAll("&lt;", "<").replaceAll("&gt;", ">").replaceAll("&amp;", "&");

/** Submit the page's own form the way a browser without JavaScript would. */
function formBody(html) {
  const form = html.match(/<form[\s\S]*?<\/form>/)[0];
  const body = new FormData();
  for (const [input] of form.matchAll(/<input[^>]*type="hidden"[^>]*>/g)) {
    body.append(unescape(input.match(/name="([^"]*)"/)[1]), unescape(input.match(/value="([^"]*)"/)?.[1] ?? ""));
  }
  return body;
}

async function submit(html, fields) {
  const body = formBody(html);
  for (const [name, value] of Object.entries(fields)) body.set(name, value);
  return fetch(`${WEB}/sign-in`, { method: "POST", headers: { origin: WEB }, body, redirect: "manual" });
}

test("Google that isn't set up is hidden, and its route reaches the API", async () => {
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  assert.doesNotMatch(page, /Continue with Google|Try the demo/);
  const start = await fetch(`${WEB}/v1/auth/google/start`, { redirect: "manual" });
  assert.equal(start.status, 303);
  assert.equal(start.headers.get("location"), `${WEB}/sign-in?error=google_unavailable`);
  assert.match(await (await fetch(start.headers.get("location"))).text(), /Google sign-in isn.{1,8}t set up yet/);
  assert.equal((await fetch(`${WEB}/api/session`, { method: "POST" })).status, 404, "the demo is off");
});

test("ask for a code, type it, land signed in, sign out", async () => {
  const protectedPage = await fetch(`${WEB}/history`, { redirect: "manual" });
  assert.match(protectedPage.headers.get("location"), /\/sign-in\?next=%2Fhistory/);

  const email = `e2e-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  const asked = await submit(page, { email });
  const sent = await asked.text();
  assert.match(sent, /Check your inbox/);
  assert.ok(!asked.headers.getSetCookie().some((value) => value.startsWith("mi_session=")), "asking signs nobody in");

  const code = await until(
    async () => apiLog.match(new RegExp(`sign-in code for ${email} .*?: (\\d{6})`))?.[1],
    "the printed code",
  );
  const verified = await submit(sent, { code });
  assert.equal(verified.status, 303);
  const cookie = verified.headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];

  const home = await fetch(`${WEB}/`, { headers: { cookie }, redirect: "manual" });
  assert.equal(home.status, 200);
  assert.ok((await home.text()).includes(email), "Home shows the signed-in address");
  assert.match(await (await fetch(`${WEB}/settings`, { headers: { cookie } })).text(), /Email code/);

  const out = await fetch(`${WEB}/v1/auth/sign-out`, { method: "POST", headers: { cookie, origin: WEB } });
  assert.equal(out.status, 200);
  assert.match(out.headers.getSetCookie().join(";"), /mi_session=""/);
});

/** What a reader can see or hear: page text and the labels attached to elements. */
function readerText(html) {
  const labels = [...html.matchAll(/\s(?:title|aria-label|placeholder|alt|content)="([^"]*)"/g)].map((match) => match[1]);
  const body = html
    .replace(/<(script|style|svg)\b[\s\S]*?<\/\1>/g, " ")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/<[^>]+>/g, " ");
  return unescape(`${body} ${labels.filter((label) => !label.startsWith("width=")).join(" ")}`).replace(/\s+/g, " ");
}

test("no developer wording on any rendered page", async () => {
  const email = `words-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  const sent = await (await submit(page, { email })).text();
  const code = await until(async () => apiLog.match(new RegExp(`sign-in code for ${email} .*?: (\\d{6})`))?.[1], "the code");
  const verified = await submit(sent, { code });
  const cookie = verified.headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];
  const headers = { cookie, "content-type": "application/json" };
  const call = (path, init) => fetch(`${API}${path}`, { headers, ...init });
  assert.equal((await call("/v1/watchlist/items", { method: "POST", body: JSON.stringify({ symbol: "NVDA" }) })).status, 201);
  const made = await call("/v1/analyses", {
    method: "POST", headers: { ...headers, "idempotency-key": `words-${Date.now()}` },
    body: JSON.stringify({ symbol: "NVDA", timeframe: "1D", depth: "basic" }),
  });
  assert.equal(made.status, 201);
  const { id } = await made.json();

  const found = [];
  const pages = ["/", "/search", "/analyses", "/history", "/settings", "/settings/billing", "/analysis/NVDA", `/analyses/${id}`, "/analysis/NOPE", "/no-such-page"];
  for (const path of [...pages, "signed-out:/sign-in", "signed-out:/tools/risk-calculator?ticker=NVDA", "signed-out:/terms", "signed-out:/privacy", "signed-out:/risk-disclaimer"]) {
    const signedOut = path.startsWith("signed-out:");
    const response = await fetch(`${WEB}${path.replace("signed-out:", "")}`, { headers: signedOut ? {} : { cookie } });
    const text = readerText(await response.text());
    assert.ok(text.length > 200, `${path} rendered`);
    for (const term of BANNED_TERMS) {
      const hit = text.match(new RegExp(term.source, term.flags.includes("g") ? term.flags : `${term.flags}g`));
      if (hit) {
        const at = text.search(term);
        found.push(`${path}: "${hit[0]}" in …${text.slice(Math.max(0, at - 60), at + 60)}…`);
      }
    }
  }
  assert.deepEqual(found, []);
  const missing = readerText(await (await fetch(`${WEB}/no-such-page`, { headers: { cookie } })).text());
  assert.match(missing, /We couldn.t find that page or ticker\. Ledgerline covers selected US stocks and ETFs\./);
});

test("a signed-out visitor can use the calculator, without prices", async () => {
  const response = await fetch(`${WEB}/tools/risk-calculator?ticker=NVDA`, { redirect: "manual" });
  assert.equal(response.status, 200);
  const html = await response.text();
  const text = readerText(html);
  assert.match(text, /Risk calculator/);
  assert.match(text, /Research tool · not investment advice/);
  assert.match(text, /Sign in free to see the daily ATR for NVDA/);
  assert.match(text, /full evidence-based report on NVDA/);
  assert.doesNotMatch(html, /187\.65|ATR14-1D/, "no prices for visitors");
  assert.ok(html.includes("/sign-up?next=%2Fanalysis%2FNVDA"), "the ticker is carried to sign-up");
  assert.match(html, /property="og:image"/);
  assert.doesNotMatch(html, /name="robots" content="noindex/);
  const image = await fetch(`${WEB}${html.match(/property="og:image" content="https?:\/\/[^/]+([^"]+)"/)[1].replaceAll("&amp;", "&")}`);
  assert.equal(image.headers.get("content-type"), "image/png");
  assert.match(await (await fetch(`${WEB}/robots.txt`)).text(), /Allow: \/tools\//);
});

test("the chart page shows what a saved report says", async () => {
  const email = `chart-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  const sent = await (await submit(page, { email })).text();
  const code = await until(async () => apiLog.match(new RegExp(`sign-in code for ${email} .*?: (\\d{6})`))?.[1], "the code");
  const cookie = (await submit(sent, { code })).headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];
  const made = await (await fetch(`${API}/v1/analyses`, {
    method: "POST", headers: { cookie, "content-type": "application/json", "idempotency-key": `chart-${Date.now()}` },
    body: JSON.stringify({ symbol: "NVDA", timeframe: "1D", depth: "deep" }),
  })).json();
  const read = async (path) => readerText(await (await fetch(`${WEB}${path}`, { headers: { cookie } })).text());
  const chart = await read("/analysis/NVDA");
  const report = await read(`/analyses/${made.id}`);
  const { facts, scenarios } = made.report;
  const money = (value) => value.toFixed(2);
  for (const shared of [facts.structure.label, scenarios[0].title, money(facts.levels[0].price)]) {
    assert.ok(chart.includes(shared), `chart shows ${shared}`);
    assert.ok(report.includes(shared), `report shows ${shared}`);
  }
  assert.ok(chart.includes(facts.levels[0].id) && chart.includes("STRUCT-1D"), "the same evidence tags");
  assert.doesNotMatch(chart, /Contracting range/);
});

test("legal pages are written, public and linked, and no optional script loads unasked", async () => {
  for (const [path, heading] of [["/privacy", "Privacy Policy"], ["/terms", "Terms of Service"], ["/risk-disclaimer", "Risk Disclaimer"]]) {
    const response = await fetch(`${WEB}${path}`, { redirect: "manual" });
    assert.equal(response.status, 200, path);
    const text = readerText(await response.text());
    assert.ok(text.includes(heading), path);
    assert.doesNotMatch(text, /has not been written|needs legal review|placeholder/i);
  }
  for (const path of ["/sign-in", "/tools/risk-calculator"]) {
    const html = await (await fetch(`${WEB}${path}`)).text();
    for (const link of ["/privacy", "/terms", "/risk-disclaimer"]) assert.ok(html.includes(`href="${link}"`), `${path} links ${link}`);
    assert.doesNotMatch(html, /<script[^>]+src="https?:\/\//, "no third-party scripts");
  }
});

test("nothing secret reaches the files the browser downloads", () => {
  const folder = `${root}/apps/web/.next/static`;
  const files = readdirSync(folder, { recursive: true }).filter((name) => String(name).endsWith(".js"));
  assert.ok(files.length > 3);
  const bundle = files.map((name) => readFileSync(`${folder}/${name}`, "utf8")).join("\n");
  for (const needle of [secret, "SESSION_SECRET", "RESEND_API_KEY", "GOOGLE_CLIENT_SECRET", "AI_API_KEY", "DATABASE_URL"]) {
    assert.ok(!bundle.includes(needle), needle);
  }
});

test("legal pages show the contact, and Delete my account really deletes", async () => {
  for (const path of ["/privacy", "/terms", "/risk-disclaimer"]) {
    assert.ok((await (await fetch(`${WEB}${path}`)).text()).includes('href="mailto:privacy@ledgerline.test"'), path);
  }
  const email = `gone-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  const sent = await (await submit(page, { email })).text();
  const code = await until(async () => apiLog.match(new RegExp(`sign-in code for ${email} .*?: (\\d{6})`))?.[1], "the code");
  const cookie = (await submit(sent, { code })).headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];
  const settings = await (await fetch(`${WEB}/settings`, { headers: { cookie } })).text();
  assert.match(settings, /Delete my account/);

  const form = [...settings.matchAll(/<form[\s\S]*?<\/form>/g)].map((m) => m[0]).find((html) => html.includes('name="confirm"'));
  const send = (confirm) => {
    const body = formBody(form);
    body.set("confirm", confirm);
    return fetch(`${WEB}/settings`, { method: "POST", headers: { origin: WEB, cookie }, body, redirect: "manual" });
  };
  const wrong = await send("not-me@auth-e2e.local");
  assert.match(await wrong.text(), /Type your account email exactly/);
  assert.equal((await fetch(`${API}/v1/me`, { headers: { cookie } })).status, 200);

  const deleted = await send(email);
  assert.equal(deleted.status, 303);
  assert.match(deleted.headers.get("location"), /\/sign-in\?error=account_deleted/);
  assert.equal((await fetch(`${API}/v1/me`, { headers: { cookie } })).status, 401);
  assert.match(await (await fetch(`${WEB}/sign-in?error=account_deleted`)).text(), /account and its data have been deleted/);
});
