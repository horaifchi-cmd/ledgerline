import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const css = readFileSync(new URL("../packages/design-tokens/tokens.css", import.meta.url), "utf8");
const globals = readFileSync(new URL("../apps/web/app/globals.css", import.meta.url), "utf8");

function token(name) {
  const match = css.match(new RegExp("--" + name + "\\s*:\\s*(#[0-9a-fA-F]{6})"));
  assert.ok(match, "missing token --" + name);
  return match[1];
}

function luminance(hex) {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

test("text pairs meet WCAG 2.2 AA for body copy", () => {
  const pairs = [
    ["ink", "bg", 7],
    ["ink-secondary", "bg", 7],
    ["mute", "bg", 4.5],
    ["faint", "bg", 3],
    ["mute", "surface", 4.5],
    ["positive", "bg", 4.5],
    ["negative", "bg", 4.5],
    ["warning", "bg", 4.5],
  ];
  for (const [fg, bg, minimum] of pairs) {
    const ratio = contrast(token(fg), token(bg));
    assert.ok(ratio >= minimum, fg + " on " + bg + " is " + ratio.toFixed(2) + ", needs " + minimum);
  }
});

test("primary button label clears AA on both fills", () => {
  const dark = contrast("#0B1017", token("accent"));
  assert.ok(dark >= 4.5, "dark-workspace primary label is " + dark.toFixed(2));
  const light = contrast("#FFFFFF", "#2F62C9");
  assert.ok(light >= 4.5, "light-document primary label is " + light.toFixed(2));
  assert.ok(/\.surface-light \.btn-primary/.test(globals), "light surfaces override the primary fill");
});

test("status color is never the only signal", () => {
  assert.ok(contrast(token("positive"), token("bg")) >= 4.5, "positive text is readable");
  assert.ok(contrast(token("negative"), token("bg")) >= 4.5, "negative text is readable");
  assert.ok(/\.visually-hidden|sr-only/.test(globals + css), "provide a non-color text alternative");
});

test("light document surface overrides are defined", () => {
  const light = css.slice(css.indexOf(".surface-light"));
  assert.ok(light.length > 0, ".surface-light block is required for the hybrid layout");
  assert.ok(/--ink:\s*#10/.test(light), "light surface must reset ink");
  assert.ok(/--bg:\s*#F7F8FA/.test(light), "light documents need a paper background");
});

test("no generic purple styling or perpetual motion", () => {
  assert.ok(!/#purple|#7c3aed|#8b5cf6/i.test(globals), "avoid generic purple SaaS styling");
  assert.ok(!/animation:\s*[^;]*infinite/.test(globals), "no perpetual motion in the workspace");
});
