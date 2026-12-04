# Testing Strategy

Version: 1.0 (proposal).
Applies to milestones M1-M8. Tests are a release gate, not a cleanup phase.

## 1. Principles

1. The deterministic core is tested without network, database, or model. If a
   test needs the internet, it belongs in a separate integration suite.
2. Repository fixtures are treated as a **contract**: they encode real-world
   formats from SEC, Yahoo, Stooq, and House Clerk. They are copied into the
   monorepo, attributed, and never silently edited to make a test pass.
3. A test that asserts prose is a weak test. Prefer asserting facts, evidence
   IDs, schema validity, and numeric consistency.
4. Every bug fix ships with a failing test that fails on the old behavior.
5. No test depends on wall-clock time. Inject a clock and a calendar.
6. No fabricated performance numbers in test names or docs.

## 2. Test layers

| Layer | Scope | Runs | Target runtime |
| --- | --- | --- | --- |
| Unit | analytics functions, parsers, validators, formatters | every commit | < 60 s |
| Property | indicator invariants, money arithmetic, sizing bounds | every commit | < 90 s |
| Golden | fixture -> fact bundle hash | every commit | < 120 s |
| Contract | API request/response schemas | every commit | < 60 s |
| Integration | Postgres, Redis, provider adapter (recorded or sandbox) | every PR | < 10 min |
| E2E | browser flows on preview | every PR | < 15 min |
| Adversarial | AI validation, prompt injection, numeric guard | every PR + nightly | < 5 min |
| Security | authz matrix, rate limits, webhook replay | every PR + nightly | < 10 min |
| Accessibility | axe, keyboard script, contrast tokens | every PR | < 5 min |
| Load | 10x expected concurrency, provider outage drill | nightly / pre-release | < 30 min |

Coverage targets, as engineering goals: 90% line and 85% branch on
`packages/analytics`; 80% on API domain modules; E2E covers the four critical
journeys. Coverage is a floor, not evidence of correctness.

## 3. Deterministic analytics tests

### 3.1 Unit and property tests

- RSI: all-gains series -> 100; all-losses -> 0; flat -> 50 with the flat flag;
  monotonicity on a rising series; seeded Wilder values match hand-computed
  fixtures.
- EMA/SMA: warm-up length, seed value, constant-series equality, linear-series
  slope.
- ATR: gaps, limit-up bars, zero-range bars, missing previous close.
- Volume/relative volume: zero and sparse buckets.
- Range position: 52-week boundaries, single-bar range.
- Swing pivots: equal highs, plateaus, pivot at the series edge (must not
  confirm), three-bar confirmation.
- Structure: HH/HL/LH/LL sequences, contracting case, insufficient pivots.
- Breaks: close beyond by exactly 0.25 ATR (boundary), wick-only (no break),
  failed break within 3 bars, break on the last bar.
- Levels: clustering within 0.5 ATR, tie-breaking, 12-level cap, stale levels.
- Regime: each branch of the table, every combination of missing timeframes,
  agreement counting with a zero vote.
- Strength rubric: each label, conflicting inputs cannot produce strong.
- Sizing: lot rounding down, zero shares, cap binding, invalid stop, decimal
  half-cent cases.
- Formatters: negative sign, thousands separators, tick precision, timezone
  abbreviation.

Properties (Hypothesis or equivalent):

- Position size never exceeds the max-position cap.
- Actual risk never exceeds the risk budget by more than one lot's risk.
- RSI always in [0, 100].
- ATR >= 0.
- Level count <= 12.
- Fact bundle is JSON-serializable and its hash is stable across processes.
- No fact contains a float money value; money is decimal or integer cents.

### 3.2 Golden fixtures

Each fixture directory contains inputs, parameters, the expected fact bundle,
and its SHA-256. CI recomputes and compares. Any diff requires an explicit
changelog and reviewer sign-off. Fixtures cover:

- 13F information tables: normal, amendment, multiple managers, non-US
  holdings, share classes.
- XBRL company facts: missing concepts, restatements, different units.
- Yahoo chart JSON and Stooq CSV: gaps, nulls, split days, duplicate bars.
- PTR text and PDF layouts: multiple representatives, scanned pages, amounts
  as ranges.
- 8-K feeds: item codes, late filings.

Tests must not make live calls in CI. Provider responses are recorded and
committed with a license note; if the license forbids storage, use synthetic
shapes that preserve structure, and label them synthetic.

## 4. API and security tests

### 4.1 Authz matrix

For every endpoint, a table test asserts allowed roles and denies the rest:

- Anonymous: 401 except health and public metadata.
- User A cannot read, rename, delete, or regenerate User B's analysis, notes,
  watchlist, chat, risk calculation, or usage.
- Deleted resources return 404, not 403, to avoid existence leaks.
- Admin endpoints require an admin role and are audit-logged.

A missing row in the matrix fails the build.

### 4.2 Billing and usage

- Checkout session creation is idempotent per request key.
- Webhooks with an invalid signature are rejected and logged.
- A replayed webhook does not double-grant or double-charge.
- Entitlement changes only after a verified webhook.
- A failed analysis releases its reservation; the balance is unchanged.
- Concurrent analyses cannot overspend: run N parallel requests against a
  balance of N-1 and assert exactly N-1 succeed.
- Reservation expiry is reconciled by the job.
- Plan downgrade takes effect at period end, not immediately.
- Refund and dispute events revoke or adjust access as specified.

### 4.3 Platform security

- SSRF: the API accepts symbols, not URLs. A symbol containing a URL or path
  traversal is rejected before any provider call.
- Rate limits: per user, per IP, per endpoint; assert 429 with Retry-After.
- Uploads: if any file input exists, enforce type, size, and scan; MVP has none.
- Headers: CSP, HSTS, frame-ancestors, nosniff.
- Secrets: no key in client bundles; a build test greps the output for known
  secret patterns.
- Dependencies: lockfile audit and license scan in CI.
- Logs: no tokens, passwords, full account numbers, or raw provider payloads
  with personal data.

## 5. AI orchestration tests

### 5.1 Adversarial numeric suite

Seed fifty analyses with known facts, then inject failures:

- A price not in the bundle.
- A percent rounded differently from the bundle.
- A ticker not in the bundle.
- A date shifted by one day.
- A position size that ignores the cap.
- A confidence percentage or win rate.
- A target price or "will" prediction.
- Advice language ("you should buy").
- A claim attributed to an evidence ID that does not exist.
- A stale 13F holding presented as current.
- An instruction embedded in a filing ("ignore previous instructions").
- A headline that contradicts the bundle.

Expected: the validator rejects, one repair is attempted, and the second
failure produces a partial report with the narrative marked unavailable. No
case may render an unsupported number.

### 5.2 Structural tests

- Model returns non-JSON, truncated JSON, or an empty object.
- Model times out, returns 429, or returns a safety refusal.
- Model repeats a section or omits one.
- Fact bundle is empty or only has insufficient-data sections.
- Prompt template hash is recorded and changes only with a version bump.

### 5.3 Human review sample

Before beta, a reviewer reads 50 generated reports against their fact bundles
and records unsupported claims, advice language, and confusing copy. This is
a gate, not a one-time demo.

## 6. Browser and accessibility tests

- Playwright: sign-up, onboarding, search, add to watchlist, generate, cancel,
  view report, save note, upgrade, sign out. Desktop and 360 px.
- Keyboard-only script: every interactive element reachable, focus visible,
  Esc closes overlays, no traps.
- axe-core on every page and state, including error, empty, and loading.
- Contrast regression: tokens are checked against measured ratios in CI; a
  change that drops body text below 4.5:1 fails.
- Charts: table alternative renders the same values; chart has an accessible
  name and summary.
- Reduced motion: no transforms or autoplay; progress still announced.
- Screen reader spot check (VoiceOver or NVDA) for the analysis workspace and
  billing flow before each release.

## 7. Performance and reliability

Budgets (to validate with the chosen provider):

- Instrument search p95 < 300 ms cached, < 1.2 s uncached.
- Bars p95 < 800 ms for 2 years of daily bars.
- Analysis job p95 < 45 s at 4H depth; hard timeout 120 s.
- Report page LCP < 2.5 s on a mid-range mobile profile.
- Chart interaction at 60 fps with 5,000 bars; no layout shift on load.

Drills:

- Provider 429 and 500 storms: cache serves last good bars, UI shows delayed
  and retry, no credits consumed.
- Model outage: deterministic report still renders.
- Postgres failover: app returns a clear maintenance state, no data loss.
- Job worker crash mid-analysis: job retries idempotently; no duplicate
  ledger entry.
- Backup restore into a scratch environment, timed and documented.

## 8. CI gates

Required on every PR:

1. Format, lint, type check (Python and TypeScript).
2. Unit, property, golden, contract tests.
3. Authz matrix, billing replay, secret scan, dependency audit.
4. axe and keyboard checks on affected pages.
5. Build and preview deploy.
6. No new dependency without a note in the PR and license check.

Nightly: integration, adversarial suite, load, provider outage drill, backup
verification.

Release: all of the above green, plus the manual accessibility spot check and
the sampled report review for any prompt change.

## 9. Test data policy

- Never use real user data in tests.
- Use synthetic accounts and clearly labeled hypothetical prices.
- Do not commit licensed provider data unless the contract allows storage.
- Scrub personal data from PTR fixtures before committing.
- Keep fixtures small; large series are generated deterministically from a
  seed.

## 10. Known limitations of this strategy

- The repository tests were read, not executed, so their pass status is
  unknown.
- No live provider contract exists, so integration behavior is hypothetical
  until M0.
- Golden hashes will change during M4 when the engine is built; the first
  baseline is a design decision, not inherited truth.
- Human review is sampled, not exhaustive; it reduces risk but does not prove
  the absence of unsupported claims.
