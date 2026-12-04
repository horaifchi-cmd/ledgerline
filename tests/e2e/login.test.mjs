// End to end: ask for a link on the sign-in page, open the link the API prints,
// land on Home signed in, then sign out. Needs a built web app and a database
// prepared with `python -m app.seed_dev`.
//
//   npm run build && npm run test:e2e
import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../..", import.meta.url));
const venv = `${root}/apps/api/.venv/bin/python`;
const python = process.env.E2E_PYTHON ?? (existsSync(venv) ? venv : "python");
const API = "http://127.0.0.1:8011";
const WEB = "http://127.0.0.1:3011";
const secret = "e2e-only-session-secret-which-is-long-enough-000000";
const shared = { SESSION_SECRET: secret, DEMO_MODE: "false", APP_URL: WEB, API_URL: API };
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
function formBody(html, email) {
  const form = html.match(/<form[\s\S]*?<\/form>/)[0];
  const body = new FormData();
  for (const [input] of form.matchAll(/<input[^>]*type="hidden"[^>]*>/g)) {
    body.append(unescape(input.match(/name="([^"]*)"/)[1]), unescape(input.match(/value="([^"]*)"/)?.[1] ?? ""));
  }
  body.append("email", email);
  return body;
}

test("request a link, open it, land signed in, sign out", async () => {
  const protectedPage = await fetch(`${WEB}/history`, { redirect: "manual" });
  assert.match(protectedPage.headers.get("location"), /\/sign-in\?next=%2Fhistory/);

  const email = `e2e-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  assert.doesNotMatch(page, /Try the demo/);
  const demo = await fetch(`${WEB}/api/session`, { method: "POST" });
  assert.ok(demo.status === 404 || demo.status === 307, "the demo session is off");

  const sent = await fetch(`${WEB}/sign-in`, { method: "POST", headers: { origin: WEB }, body: formBody(page, email) });
  assert.match(await sent.text(), /Check your inbox/);

  const link = await until(async () => apiLog.match(new RegExp(`sign-in link for ${email}.*?(http\\S+)`))?.[1], "the printed link");
  const verified = await fetch(link, { redirect: "manual" });
  assert.equal(verified.status, 303);
  assert.equal(verified.headers.get("location"), `${WEB}/`);
  const cookie = verified.headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];

  const home = await fetch(`${WEB}/`, { headers: { cookie }, redirect: "manual" });
  assert.equal(home.status, 200);
  assert.ok((await home.text()).includes(email), "Home shows the signed-in address");

  const settings = await (await fetch(`${WEB}/settings`, { headers: { cookie } })).text();
  assert.match(settings, /Email link/);

  const reused = await fetch(link, { redirect: "manual" });
  assert.match(reused.headers.get("location"), /error=link_invalid/);

  const out = await fetch(`${WEB}/v1/auth/sign-out`, { method: "POST", headers: { cookie, origin: WEB } });
  assert.equal(out.status, 200);
  assert.match(out.headers.getSetCookie().join(";"), /mi_session=""/);
  const token = new URL(link).searchParams.get("token");
  const access = apiLog.split("\n").filter((line) => line.includes("GET /v1/auth/magic-link/verify"));
  assert.ok(access.length > 0 && access.every((line) => !line.includes(token)), "the token is not in the access log");
});

test("typing the emailed code signs in", async () => {
  const email = `code-${Date.now()}@auth-e2e.local`;
  const page = await (await fetch(`${WEB}/sign-in`)).text();
  const sent = await (await fetch(`${WEB}/sign-in`, { method: "POST", headers: { origin: WEB }, body: formBody(page, email) })).text();
  const code = await until(async () => apiLog.match(new RegExp(`sign-in code for ${email}: (\\d{6})`))?.[1], "the printed code");
  const body = formBody(sent, email);
  body.set("code", code);
  const verified = await fetch(`${WEB}/sign-in`, { method: "POST", headers: { origin: WEB }, body, redirect: "manual" });
  assert.equal(verified.status, 303);
  const cookie = verified.headers.getSetCookie().find((value) => value.startsWith("mi_session=")).split(";")[0];
  const home = await fetch(`${WEB}/`, { headers: { cookie }, redirect: "manual" });
  assert.ok((await home.text()).includes(email));
});
