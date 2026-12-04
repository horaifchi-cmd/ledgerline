# Implementation Roadmap

Version: 1.2 (M1-M6 shipped in fixture build; M7 next).
Assumption: two engineers (one senior full-stack, one backend/data) plus
part-time design. One engineer roughly doubles the calendar time.
Open commercial blockers remain: licensed market data (D1), real identity (D3),
billing/merchant (D6), and a configured AI provider and budget (D8).

## 1. Sequencing logic

Build trust before breadth:

1. Prove the data license and the data pipeline.
2. Build the deterministic engine and its tests before any AI prose.
3. Build one excellent analysis screen before a dashboard of mediocre ones.
4. Add money (billing, credits) only when the core loop retains users.
5. Add the repository's breadth (13F, screener, tax, Congress) only after the
   workspace is solid.

## 2. Milestones

### M0: Decisions and provider spike (1 week)

Objective: remove the blockers that change the architecture.

Work:

- Choose the commercial market-data provider; obtain trial keys and written
  display rights.
- Verify 2+ years of intraday history for a sample of 20 symbols.
- Confirm auth vendor and Stripe merchant availability.
- Confirm AI provider, budget per analysis, and data-retention terms.
- Approve MVP market scope (US stocks/ETFs only) and no-execution stance.

Deliverables: signed-off decision records, a spike notebook with real latency
and coverage numbers, a cost model with vendor quotes.

Exit: no open blocker in `docs/DECISIONS/`.

### M1: Foundations (2 weeks)

Objective: a deployable skeleton with identity and design tokens.

Work:

- Monorepo, CI, linting, type checks, unit test runners.
- Design tokens generated from one source; base components (button, input,
  dialog, table, badge, toast).
- Postgres schema for users, profiles, sessions, subscriptions, entitlements.
- Auth flows, session middleware, route protection.
- App shell: rail, top bar, mobile tabs, command palette placeholder.
- Preview and staging environments.

Tests: auth flow e2e, token contrast snapshot, migration up/down.

Exit: a new user can register, verify, sign in, see an empty shell, and sign
out on desktop and mobile.

### M2: Instruments and overview (1.5 weeks) — shipped

Objective: search a real universe and land on a useful home.

Work:

- Provider adapter for instrument search and metadata.
- Instrument table, seed script, search endpoint with cache and rate limit.
- Watchlist CRUD and UI.
- Overview page with watchlist, recent analyses (empty), usage, and primary
  action.
- Empty and sample states, clearly labeled.

Tests: search relevance on a fixture set, watchlist authz, empty states.

Exit: a user can find a supported symbol, add it to a watchlist, and open the
analysis route.

Status: shipped in the local build. Profiles, watchlists, reference search, the
usage ledger, and the honest 501 analysis boundary are wired to PostgreSQL.
Still open before production: D1 market-data license, D3 identity, and D6
billing/merchant.

### M3: Bars and chart (2 weeks) — shipped in fixture build

Objective: render correct data with provenance.

Work:

- Bars ingestion, normalization, cache, and license-aware storage.
- Timeframe validation and insufficient-history states.
- Candlestick chart with volume, crosshair, zoom, pan, levels overlay API.
- Data freshness indicator and "view as table" alternative.
- Provider outage handling and retry.

Tests: bar normalization golden tests, timezone and DST cases, chart data
contract, insufficient-history matrix.

Exit: 20 symbols x 5 timeframes render correct, sourced, timestamped bars.

Status: 20 symbols x 5 timeframes are stored and served from PostgreSQL as
deterministic synthetic fixtures, with 300 bars per window, 260 required for
computed context, DST-correct session slots, provenance/freshness labels, a
candlestick and volume chart, and an accessible table. Production remains
blocked on D1: a licensed feed with written commercial display and
redistribution rights. No synthetic bar is presented as live.

### M4: Deterministic engine (4 weeks) — shipped in fixture build

Objective: the analytical core, independently tested.

Work:

- Build the technical engine that the repository does not contain: swing
  structure, levels, momentum, volatility, volume, regime, and multi-timeframe
  logic in `packages/analytics`.
- Typed inputs/outputs; evidence IDs; status per section.
- Golden tests from repository fixtures plus independently computed cases.
- Analysis job: fetch, validate, compute, persist fact bundle.
- Deterministic report rendering without AI.

Tests: unit and property tests, boundary conditions, missing data, split
adjustment, timezone edges, reproducibility by hash.

Exit: an analysis with no AI produces a complete, evidence-linked report and
the same hash on re-run.

Status: shipped in the local build. `packages/analytics` computes normalized
bars, SMA/EMA, RSI, ATR, relative volume, pivots, clustered levels, regime and
multi-timeframe alignment, and conditional scenarios; reports are persisted as
immutable versions with evidence rows and reproducible input/output hashes.
`POST /v1/analyses` charges the ledger only after storage, and the web report
page renders the stored bundle. Still open before production: D1 market-data
license, D3 identity, D6 billing/merchant, and D8 AI provider (M5).

### M5: AI narration and validation (2.5 weeks) — shipped in fixture build

Objective: prose that cannot invent numbers.

Work:

- Prompt templates and JSON schema.
- Fact-bundle serializer with evidence IDs.
- Validators: schema, evidence existence, numeric claims, banned phrases,
  advice language.
- Repair retry, partial-report fallback, cost and latency capture.
- Analysis workspace UI: header, chart, sections, evidence drawer, scenario
  cards, generate flow, progress, cancel.
- Copilot scoped to analysis with citations.

Tests: adversarial prompts, injected instructions in filings, numeric
mismatch, schema failure, model timeout, cost ceiling.

Exit: 50 seeded analyses pass validation; zero unsupported numbers in a
sampled review; a model outage degrades to a deterministic report.

Status: shipped in the local build. Narration is optional and fail-closed. The
provider adapter, prompt templates, strict schema, evidence and numeric
validation, one repair attempt, timeout and cost ceilings, and per-version
model metadata are implemented. Tests cover injection, unsupported numbers,
unknown evidence, advice and prediction language, markup, ticker and timeframe
consistency, repair, timeout, unconfigured provider, and cost ceiling. A
50-report seeded corpus uses narratives composed from deterministic sections
and passes validation with zero unsupported numbers. No licensed AI provider is
configured, so every currently stored report shows the deterministic fallback.
The scoped copilot answers from the stored evidence index with citations and
never calls a model.

### Stage A: AI research note — merged (PR #1)

Native Anthropic and OpenAI-compatible providers, monthly spend guard
(`ai_spend`), credits checked before any model call, one generation per user at a
time, demo-only `app.tools.narrate_version`, and `app.tools.measure_narration`.
Live check on synthetic data with `gemini-3.5-flash-lite`: the smoke test passes;
notes passed 9/10 Basic, 8/10 Deep and 3/10 Advanced, with 0, 2 and 7 provider
errors whose cause was not captured. Estimated cost per report is about USD
0.004-0.005. Open: confirm token prices and tier, explain the provider errors.
The Anthropic provider has no live verification.

### Sign-in — merged (PR #2)

Google (shown only when configured) or an emailed 6-digit code, Free plan on
first login, local-only demo. Not yet verified against real Google or a real mail
provider. Terms and Privacy are still placeholders.

### Trader wording and note style — merged (PRs #5, #6)

Reader-facing copy in `apps/web/lib/copy.ts`; the end-to-end test fails on listed
developer terms on any rendered page. AI notes (prompt `m5-narrative-1.6`) retry
once on 429, 503 or timeout. Gemini free tier on synthetic data passed 12 of 12
(4 per depth), a small sample.

### Free value — merged (PR #7)

Public `/tools/risk-calculator`, Free plan limits from
`packages/plans/plans.json` (AI summary, 1D Basic and Deep, 3 copilot questions,
30-day history), Regime checks marked passed or failed, phone-width chart.
The chart page's separate browser analysis has since been removed: it reads
`GET /v1/instruments/{symbol}/context`, the same engine run a Deep report stores.

### Legal pages and cookie choice — merged (PR #9)

Privacy, Terms and Risk Disclaimer drafts (`docs/legal/`, unreviewed), a cookie
choice that keeps optional scripts off by default, and a local demo-credit tool.
Hosting options are proposed in `docs/DEPLOY.md`. Payments later: YouCan Pay,
prepaid, no automatic renewal.

### Beta deployment — setup merged (PRs #10, #11), not deployed

Render and Neon setup in `render.yaml` and `docs/DEPLOY.md`: one-time database
step without a demo user, startup safety checks, backup and outside-check scripts.
Rehearsed locally; nothing is live.

### Account deletion and contact — in review

Settings → Delete account (`migrations/0006_account_deletion.sql`). Legal pages
show `LEGAL_CONTACT_EMAIL` when set; the outside check fails until it is.

### M6: History and notes (1.5 weeks) — shipped in fixture build

Objective: continuity and trust.

Work:

- Save, rename, note, version, compare, soft delete and restore.
- History list, filters, search, cursor pagination.
- Immutable version snapshots and provenance display.
- Export a single report as Markdown (cheap, useful, low risk).

Tests: authz per resource, version immutability, delete/restore, filter
correctness.

Exit: a user can save, find, annotate, regenerate, and compare analyses without
losing the old version.

Status: shipped in the local build. The archive filters by query, symbol,
timeframe, depth, and status, paginates by `(updated_at, id)` cursor, and hides
soft-deleted analyses unless explicitly included. Users can rename an analysis
without changing its instrument, annotate the latest stored version, regenerate
under new settings, compare any two versions by section and evidence diff,
export deterministic Markdown when `features.export` is granted, move an
analysis to trash, and restore it. Regeneration appends an immutable version and
charges once; notes, evidence, and every earlier version are retained. Still open
before production: D1 market-data license, D3 identity, D6 billing/merchant, and
D8 AI provider.

### M7: Billing and usage (2 weeks)

Objective: server-authoritative monetization.

Work:

- Plans, entitlements, credit weights, reservations, ledger.
- Stripe Checkout, portal, webhook with signature and idempotency.
- Limit states, upgrade path, invoice access.
- Usage meter and ledger UI.
- Failed payment, cancellation, refund handling.

Tests: webhook replay, duplicate checkout, reservation expiry, failed job
release, entitlement sync, plan downgrade at period end.

Exit: a test-mode subscription upgrades access only after webhook; failed
analyses never consume credits; limits hold under concurrent requests.

### M8: Hardening and launch readiness (2 weeks)

Objective: ship without surprises.

Work:

- Accessibility audit and fixes (axe, manual keyboard, screen reader).
- Security review: authz matrix, rate limits, CSP, dependency scan, secret
  scan, webhook replay.
- Load test at 10x expected concurrency; query plan review; indexes.
- Error budgets, alerts, dashboards, runbooks, backup restore drill.
- Legal copy: terms, privacy, risk disclosure, data attribution.
- Documentation split: DATA_SOURCES, AI_ANALYSIS_METHOD, SECURITY, TESTING,
  DEPLOYMENT, KNOWN_LIMITATIONS.

Exit: every item in `docs/PRODUCT_REQUIREMENTS.md` section 13 is checked.

### M9: Private beta (1 week)

Objective: learn before scaling.

Work:

- Invite 20-50 target users.
- Instrument activation, completion, save, and feedback.
- Weekly review of failed analyses, cost, and support tickets.
- Fix the top three friction points only; resist scope creep.

Exit: activation >= 30%, completion >= 95%, no severity-1 security or data
issues.

## 3. Phase 2 candidates (after MVP evidence)

Ordered by reuse and value:

1. 13F copy and track (port `edgar13f`), with a reviewed CUSIP map.
2. Screener over a licensed universe (port `screen.py`).
3. Alerts and watchlist notifications (port alert semantics, replace quotes).
4. Portfolio import, rebalance, and tax lots.
5. Fundamentals panel (port `facts.py`).
6. News and 8-K monitor with a licensed feed.
7. Congress disclosures (port `ptr.py`), only with editorial review.
8. Team workspaces and sharing.

Execution and automated trading remain a separate project with its own
security and compliance gate.

## 4. Complexity estimates

| Feature | Engineer-weeks | Risk |
| --- | --- | --- |
| Auth + account lifecycle | 1.0 | low |
| Design system + base components | 2.0 | medium |
| App shell + responsive nav | 1.0 | low |
| Instrument search + watchlist | 1.5 | medium (provider) |
| Bars pipeline + cache | 2.0 | high (license, quality) |
| Chart + overlays + a11y | 2.5 | medium |
| Deterministic engine (net-new) | 4.0 | high (correctness) |
| AI orchestration + validation | 2.5 | high (trust) |
| Analysis workspace UI | 2.5 | medium |
| Risk calculator | 1.0 | medium (metadata) |
| History + versions + notes | 1.5 | low |
| Billing + entitlements + usage | 2.5 | high (money) |
| Copilot | 1.5 | medium |
| Observability + CI/CD | 1.0 | low |
| QA, security, accessibility | 2.0 | medium |
| Legal and launch ops | 1.0 | medium |
| **Total** | **~29** |  |

The milestone durations sum to about 19.5 sequential weeks. With two engineers
and deliberate overlap between M3/M4 and M5/M6, expect 16-18 calendar weeks
from approval to private beta. One engineer should plan 22-26 weeks.
The M0 provider and legal lead time is excluded and can add 2-6 weeks. The estimate excludes provider procurement delays and legal review.

## 5. First implementation milestone recommendation

Approve M0 and M1 only.

M0 is not code. It is the data contract, license, and cost decisions that
determine whether the product can exist commercially. Starting to build before
those are signed is how projects end up rewriting the data layer.

M1 proves the foundation: monorepo, design tokens, auth, database, app shell,
CI. It is low-risk, visible, and creates the rails every later milestone needs.

Do not start the analysis UI until M4's deterministic contract is frozen.

## 6. Definition of done for every milestone

- Objective stated and scoped.
- Files changed listed.
- Tests added and passing in CI.
- Accessibility checked for touched surfaces.
- Error, empty, loading, and mobile states implemented.
- Documentation updated (including known limitations).
- Demo recorded or reproducible steps written.
- No new secret, dependency, or vendor without a decision record.
- Cost and latency impact measured.
