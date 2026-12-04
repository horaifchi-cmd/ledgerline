// Checks a running deployment from outside. Signs nobody in and changes nothing.
//
//   node scripts/smoke.mjs https://your-web-address https://your-api-address
const [web, api] = process.argv.slice(2).map((url) => url?.replace(/\/$/, ""));
if (!web || !api) {
  console.error("usage: node scripts/smoke.mjs <web url> <api url>");
  process.exit(2);
}
let failed = 0;
async function check(name, url, test, init) {
  try {
    const response = await fetch(url, { redirect: "manual", signal: AbortSignal.timeout(120_000), ...init });
    const problem = await test(response, await response.text());
    console.log(problem ? `FAIL  ${name}: ${problem}` : `ok    ${name}`);
    if (problem) failed += 1;
  } catch (error) {
    console.log(`FAIL  ${name}: ${error.message}`);
    failed += 1;
  }
}
const status = (want) => (response) => (response.status === want ? null : `HTTP ${response.status}`);
const has = (...needles) => (response, text) =>
  response.status !== 200 ? `HTTP ${response.status}` : needles.find((n) => !text.includes(n)) ? `missing "${needles.find((n) => !text.includes(n))}"` : null;

await check("API is up", `${api}/v1/live`, has('"ok"'));
await check("API reaches the database", `${api}/v1/health`, has('"database":"ok"', '"instruments":20'));
await check("demo is off", `${api}/v1/auth/config`, has('"demo":false', '"emailDelivery":"email"'));
await check("API documentation is hidden", `${api}/docs`, status(404));
await check("accounts need a session", `${api}/v1/me`, status(401));
await check("sign-in page", `${web}/sign-in`, has("Email me a sign-in code", "/privacy", "/risk-disclaimer"));
await check("no demo link", `${web}/sign-in`, (r, text) => (text.includes("Try the demo") ? "demo link shown" : null));
await check("demo session refused", `${web}/api/session`, status(404), { method: "POST" });
await check("calculator is public", `${web}/tools/risk-calculator`, has("Risk calculator", "not investment advice"));
await check("app pages are protected", `${web}/history`, (r) => (r.headers.get("location")?.includes("/sign-in") ? null : `HTTP ${r.status}`));
await check("privacy", `${web}/privacy`, has("Privacy Policy"));
await check("legal contact address is set", `${web}/privacy`, has("mailto:"));
await check("security headers", `${web}/sign-in`, (r) => (r.headers.get("strict-transport-security") && r.headers.get("x-frame-options") ? null : "headers missing"));
process.exit(failed ? 1 : 0);
