// End to end: ask for a code on the sign-in page, type the code the API prints,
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
const shared = { SESSION_SECRET: secret, DEMO_MODE: "false", GOOGLE_CLIENT_ID: "", GOOGLE_CLIENT_SECRET: "", APP_URL: WEB, API_URL: API };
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
