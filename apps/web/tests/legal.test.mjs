import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

import { consentCookie, optionalAllowed, readConsent } from "../lib/consent.mjs";
import { isPublicPath } from "../lib/public-paths.mjs";

const web = fileURLToPath(new URL("..", import.meta.url));
const out = `${web}/.test-build-legal`;
let legal;

before(async () => {
  mkdirSync(out, { recursive: true });
  const code = ts.transpileModule(readFileSync(`${web}/lib/legal.ts`, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  writeFileSync(`${out}/legal.mjs`, code);
  legal = await import(pathToFileURL(`${out}/legal.mjs`).href);
});
after(() => rmSync(out, { recursive: true, force: true }));

const text = (doc) => [doc.title, doc.intro, ...doc.sections.flatMap((s) => [s.heading, ...(s.body ?? []), ...(s.points ?? [])])].join(" ");

test("the drafts cover what the app does and carry no draft label", () => {
  const privacy = text(legal.privacyPolicy(legal.operator({})));
  for (const topic of [/email/i, /Google/, /notes/, /IP/, /AI provider/, /cookie/i, /delete your account/i, /passwords/i]) assert.match(privacy, topic);
  assert.match(privacy, /You can delete your account in Settings/);
  assert.match(privacy, /scrambled fingerprint/);
  const terms = text(legal.termsOfService(legal.operator({})));
  assert.match(terms, /can't place, route or manage orders/);
  assert.match(terms, /advice/);
  assert.match(text(legal.riskDisclaimer()), /lose you money/);
  for (const doc of [privacy, terms]) assert.doesNotMatch(doc, /draft|legal review|placeholder|TODO|\[/i);
});

test("an operator name and contact appear only when they are set", () => {
  const who = legal.operator({ LEGAL_ENTITY_NAME: "Example SARL", LEGAL_CONTACT_EMAIL: "help@example.test" });
  assert.match(text(legal.privacyPolicy(who)), /Example SARL[\s\S]*help@example\.test/);
  assert.match(text(legal.privacyPolicy(legal.operator({}))), /will be published here before public launch/);
  for (const doc of [legal.privacyPolicy(who), legal.termsOfService(who), legal.riskDisclaimer(who)]) {
    assert.equal(doc.contact, "help@example.test");
    assert.match(text(doc), /help@example\.test/, doc.title);
  }
});

test("the repository marks the wording as a draft", () => {
  for (const file of ["lib/legal.ts", "app/privacy/page.tsx", "../../docs/legal/README.md"]) {
    assert.match(readFileSync(`${web}/${file}`, "utf8"), /Draft · needs legal review/);
  }
});

test("nothing optional is allowed until the visitor says so", () => {
  for (const cookies of ["", "mi_session=x", "ll_consent=essential", "ll_consent=allx", "x_ll_consent=all"]) assert.equal(optionalAllowed(cookies), false, cookies);
  assert.equal(optionalAllowed("a=1; ll_consent=all"), true);
  assert.equal(readConsent("ll_consent=essential; b=2"), "essential");
  assert.match(consentCookie("all", true), /ll_consent=all; Path=\/; Max-Age=\d+; SameSite=Lax; Secure/);
  assert.match(consentCookie(null, false), /Max-Age=0/);
});

test("legal pages are public", () => {
  for (const path of ["/privacy", "/terms", "/risk-disclaimer"]) assert.ok(isPublicPath(path), path);
});
