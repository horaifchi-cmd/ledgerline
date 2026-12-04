# Product Requirements — Market Intelligence Workspace

Version: 1.0 (pre-implementation).
Owner: product.
Status: awaiting approval.

## 1. Problem

Serious retail traders can get price charts anywhere. What they cannot easily
get is a **disciplined, reproducible analytical workflow**: multi-timeframe
context, structure and levels derived from actual data, explicit uncertainty,
position sizing that respects their own limits, and a record of what they
thought and why.

The source repository proves the demand for that workflow (2,300 stars) but
ships it as eleven CLI scripts driven by an AI host. The product turns the
method into a fast, trustworthy workspace.

## 2. Product statement

"Understand the market. Evaluate the evidence. Assess the risk. Make informed
decisions."

A premium research workspace where a trader selects an instrument, generates a
structured analysis with visible evidence and provenance, explores conditional
scenarios, sizes a position against their own risk rules, and keeps the result
in a searchable history.

It is decision support and education. It is not advice, not a signal service,
not a broker, and not a predictor.

## 3. Target user

Primary: a discretionary retail trader with 2+ years of experience, $5k-$250k
of investable capital, who already uses TradingView or a broker chart, keeps
notes in a spreadsheet or journal, and wants a repeatable second opinion.

They are skeptical of AI. They will abandon a product that invents a number,
hides its data source, or presents a guess as a conclusion.

Secondary: a fundamentals-led investor who copies or tracks well-known funds
and wants portfolio context (Phase 2).

Not the target for MVP: institutional desks, high-frequency traders, options
specialists, crypto-native users, absolute beginners seeking signals.

## 4. Jobs to be done

1. "Tell me what the market is doing on this instrument, with evidence I can
   check."
2. "Show me the levels and scenarios that matter, and what would invalidate
   them."
3. "Help me size this trade so I do not blow my risk budget."
4. "Keep my research so I can come back, compare, and not repeat myself."
5. "Be honest when the data is missing, delayed, or inconclusive."

## 5. Value proposition

- **Evidence first.** Every conclusion links to an observation, a calculation,
  a timestamp, and a source.
- **Deterministic numbers.** Prices, indicators, position sizes, and risk are
  computed in code, never by a language model.
- **Conditional scenarios.** Bull, bear, and neutral cases each carry
  conditions, invalidation, and limitations. No single prediction.
- **Risk visible.** Position size, stop distance, and R multiple sit next to
  the analysis, not behind another tab.
- **Honest uncertainty.** Missing data, insufficient history, conflicting
  timeframes, and model limits are first-class states.
- **Continuity.** Saved, versioned analyses with notes. Nothing silently
  overwritten.

## 6. MVP boundaries

### In

- Email/password authentication (or OAuth) and session management.
- US-listed stocks and ETFs only.
- One instrument per analysis; timeframes 15m, 1h, 4h, 1d, 1w where the
  provider has sufficient history.
- Deterministic analysis: trend/structure, support/resistance, momentum,
  volatility, volume context, multi-timeframe alignment.
- AI narrative over those facts, schema-validated, with a numeric claim guard.
- Risk calculator with instrument metadata and fees.
- History: list, filter, search, open, rename, note, delete, version.
- Plans, credits, usage meter, Stripe checkout and webhooks.
- Responsive web app, WCAG 2.2 AA target.

### Out

- Order placement, broker connections, paper trading.
- Copying 13F portfolios, screener, scanner, journal, portfolio analytics,
  alerts, tax, Congress disclosures.
- Forex, metals, indices, crypto, options, futures, short selling.
- Mobile native apps, team accounts, API access for customers.
- Social features, leaderboards, performance claims.

These are deferred, not rejected. The architecture must leave seams for them.

## 7. Core workflows

### W1: First analysis (activation)

1. User signs up and lands on onboarding.
2. Selects experience level (optional), markets of interest (optional), and
   analytical interests (optional). All skippable.
3. Lands on Overview with a sample analysis marked **Sample data**.
4. Searches a symbol, selects it, lands on the analysis workspace.
5. Chooses timeframe and depth; sees credit cost before submitting.
6. Generates. Sees progress stages. Gets a report in under 30 seconds p95.
7. Expands evidence, reads scenarios, opens the risk calculator.
8. Saves with a name; sees it in History.

Definition of activated: first analysis completed **and** saved, or revisited
within 24 hours.

### W2: Return visit

1. Overview shows watchlist, recent analyses, usage, and a single primary
   action.
2. User reopens an analysis, sees the data timestamp and version, adds a note.
3. Optionally regenerates: explicit "new version", old version retained.

### W3: Risk sizing

1. From an analysis, user opens Risk.
2. Inputs account balance, currency, risk %, entry, stop, fees.
3. Sees risk amount, position size, stop distance, R multiple, cost drag, and
   warnings for missing metadata.
4. Can save the calculation to the analysis.

### W4: Subscription

1. User hits a credit limit.
2. Sees a non-manipulative explanation of the limit and reset date.
3. Upgrades through Stripe Checkout.
4. Returns to the app with entitlements applied only after webhook
   verification, not on the redirect.

## 8. Functional requirements

### 8.1 Authentication and account

- Sign up, sign in, sign out, password reset, email verification.
- Session expiry and revocation; secure, httpOnly cookies.
- Account deletion with explicit consequences and a grace period.
- Data export (JSON/CSV) on request.
- No unnecessary personal data. Display name optional.

### 8.2 Instruments and watchlist

- Search by symbol or name, debounced, server-side.
- Result row: symbol, name, exchange, asset class, data status, delayed flag.
- Only instruments with a verified provider mapping are selectable.
- Watchlist add/remove/reorder; limit by plan.
- Empty state with suggested liquid symbols (clearly examples, not advice).

### 8.3 Analysis request

- Inputs: instrument, timeframe, depth (standard/deep), modules.
- Server shows estimated credit cost before generation.
- One active generation per user+instrument+timeframe; duplicate submit is
  idempotent.
- Rate-limited per user and per IP.
- If history is insufficient for a timeframe, the timeframe is disabled with
  the reason, not silently substituted.

### 8.4 Deterministic analysis

- Trend and structure: swing highs/lows with a documented lookback, higher
  highs/higher lows, break of structure, range detection.
- Levels: clustered swing points, prior highs/lows, round numbers only if
  labeled as such. No invented levels.
- Momentum: RSI(14), MACD(12,26,9), rate of change. Explicitly note that these
  are mathematically related and not independent evidence.
- Volatility: ATR(14), realized volatility, Bollinger width.
- Volume: relative volume, unusual volume, with missing-volume state.
- Multi-timeframe: 1w/1d/4h/1h alignment matrix; conflicts shown, not resolved
  by force.
- Regime: trending, range-bound, high volatility, low volatility, transitioning,
  insufficient evidence, with the rule that produced it.
- Every section returns `status: ok | partial | unavailable` and reasons.

### 8.5 AI report

- Sections: executive summary, regime, structure, levels, momentum,
  multi-timeframe, scenarios (bull/bear/neutral), risk notes, evidence,
  uncertainty.
- Model receives a frozen fact bundle; it may not introduce prices, levels,
  indicator values, or statistics not present in the bundle.
- Output validated against JSON Schema; numeric tokens checked against the
  bundle; failures repaired once, then a safe partial report is shown.
- Every factual paragraph carries evidence references (observation IDs).
- No confidence percentage. Qualitative evidence strength uses a documented
  rubric ("strong, moderate, weak, conflicting, insufficient").
- Model, prompt, and fact-bundle versions stored with the report.

### 8.6 Copilot

- Scoped to the open analysis; suggested questions, free text.
- Answers cite the same evidence IDs and may say "not available".
- No trade instructions, no predictions, no invented history.
- Conversation persisted per analysis, deletable.
- Token and cost limits per plan.

### 8.7 Risk calculator

- Inputs: account balance, account currency, risk %, entry, stop, instrument,
  fees, optional target.
- Instrument metadata: tick size, contract multiplier, currency, lot rules.
- Outputs: risk amount, position size (units and notional), stop distance,
  reward at target, R multiple, estimated fees, effective risk after fees.
- Decimal arithmetic; explicit rounding rules; refuses when metadata is
  missing.
- Saved with the analysis, versioned by input hash.

### 8.8 History

- List with symbol, timeframe, created, status, saved state, credit cost.
- Filter by symbol, timeframe, date; search by name and notes.
- Open, rename, add note, duplicate, delete (soft delete + confirmation).
- Regeneration creates a new version; compare two versions by section.
- Retention follows plan; deletion is real and documented.

### 8.9 Billing and usage

- Plans: Free, Pro, Elite (prices to be approved).
- Credit weights: basic 1, deep 3, advanced report 8 (initial hypothesis).
- Credits reserved at job start, committed on success, released on failure.
- Append-only usage ledger; balance is derived, never edited in place.
- Stripe Checkout, Customer Portal, webhooks with signature verification and
  idempotency.
- Entitlements enforced in the API on every gated action.
- Transparent usage before and after generation; reset date visible.

### 8.10 Notifications (in-app only for MVP)

- Analysis complete, analysis failed, credit limit reached, payment failed.
- No marketing notifications without consent.

## 9. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Performance | LCP p75 < 2.0 s on desktop cable; route transitions < 200 ms; cached API p95 < 300 ms; analysis p95 < 30 s. |
| Availability | 99.5% monthly for authenticated app; graceful degradation for provider outage. |
| Security | OWASP ASVS L2 target; tenant isolation tests; secrets only server-side; signed webhooks. |
| Privacy | Data minimization, export, deletion, retention policy, no trading data sold. |
| Accessibility | WCAG 2.2 AA, keyboard complete, visible focus, reduced motion, chart summary table. |
| Responsive | 360 px to 1920 px, no horizontal overflow, touch targets >= 44 px. |
| Observability | Structured logs, traces, error tracking, provider health, cost per analysis. |
| Compliance | Research/education positioning, risk disclosure, terms, privacy, data attribution. |

## 10. Success metrics

Activation:

- Signup to first analysis completed: >= 40%.
- First analysis to saved or revisited in 24 h: >= 35%.
- Time to first analysis: median < 4 minutes.

Engagement:

- Weekly analyses per activated user: >= 2.
- Analysis completion rate: >= 97% (excluding provider outages).
- Repeat analysis rate within 7 days: >= 25%.
- Copilot question rate per analysis: 20-60% (too low means unclear value; too
  high may mean the report is insufficient).

Quality:

- Report regeneration due to "wrong/unsupported" feedback: < 2%.
- Numeric claim validation failure rate: < 0.5% of reports.
- p95 analysis latency: < 30 s.
- Support tickets per 100 analyses: < 2.

Business:

- Free to Pro conversion: 3-8% (hypothesis).
- Monthly churn: < 6% for Pro.
- Gross margin per analysis: >= 70% after data and model costs.
- Cost per analysis: tracked, target < $0.35 blended.

Guardrails:

- Zero fabricated data incidents.
- Zero unauthorized entitlement grants.
- Zero cross-tenant data exposures.

## 11. Data requirements

- Instruments: symbol, name, exchange, asset class, currency, tick size,
  contract multiplier, lot rules, provider IDs, active status, data status.
- Bars: symbol, timeframe, open/high/low/close/volume, timestamp (UTC),
  timezone, source, delay status, quality flags.
- Analyses: inputs, fact bundle, sections, evidence, scenarios, versions,
  model/prompt versions, timestamps, cost.
- Risk: inputs, instrument metadata version, outputs, rounding method.
- Usage: reservation, commit, release, reason, idempotency key.
- Audit: actor, action, resource, before/after, IP, timestamp.

Data quality rules:

- Never mix providers within one series without an explicit label.
- Never backfill a gap silently.
- Mark delayed vs historical vs live.
- Store the provider and fetch time with every bar set.
- Refuse to analyze when the required history is insufficient.

## 12. Cost assumptions (to validate)

- Market data with commercial display rights: $50-$500/month depending on
  provider and delay.
- AI narrative: 6k-20k input tokens and 1k-3k output tokens per report.
- Infrastructure at MVP: $50-$150/month (web, API, Postgres, Redis, storage).
- Stripe: 2.9% + $0.30 per transaction.
- Estimated blended cost per analysis: $0.08-$0.35.

These are planning assumptions, not quotes. They must be replaced with vendor
quotes before pricing is approved.

## 13. Acceptance criteria for MVP

The MVP is not ready until all of the following are demonstrated:

1. Register, sign in, sign out, reset password, delete account.
2. Search a supported instrument and see its source and timestamp.
3. Chart renders correct bars for each supported timeframe.
4. Generate a structured analysis; inputs validated; missing data handled.
5. Deterministic calculations independently tested.
6. AI output follows the schema; unsupported claims blocked by the validator.
7. Scenarios are conditional and include invalidation.
8. Risk calculations correct across unit and currency cases.
9. Save, rename, note, revisit, compare, and delete analyses.
10. Usage limits enforced server-side; failed jobs do not consume credits.
11. Billing state verified by webhook, not by redirect.
12. User data isolated; authorization tested per endpoint.
13. Errors are graceful and actionable; inputs preserved.
14. Desktop and mobile pass QA; keyboard and screen-reader paths pass.
15. Security review and dependency scan complete.
16. Tests pass in CI; coverage gates met for the analytics package.
17. Known limitations documented and visible in the product.
18. No fake real-time data; no unverified performance claims.

## 14. Open decisions

See `docs/DECISIONS/` and `docs/RISKS_AND_DEPENDENCIES.md`. The blocking ones
are the data provider and license, the MVP market scope, whether any execution
is in scope (recommendation: no), the AI provider and budget, and pricing.
