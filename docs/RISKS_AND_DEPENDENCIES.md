# Risks and Dependencies

Version: 1.0 (pre-implementation).
Scoring: likelihood and impact are low, medium, high, critical. Owner is a
role, not a person, until the team is staffed.

## 1. Top risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner |
| --- | --- | --- | --- | --- | --- |
| R1 | Market-data license does not permit commercial display or redistribution | High | Critical | Contract a provider with written display rights before building the data layer; keep a provider interface; budget for it. | Product + legal |
| R2 | The repository has no technical-analysis engine, so the core screen is net-new | Certain | High | Plan M4 as new work; do not promise reuse; hire or allocate quant-literate engineering. | Engineering |
| R3 | AI narrates a number that is not in the fact bundle | Medium | Critical | Numeric claim validator, evidence IDs, partial-report fallback, sampled human review, incident process. | AI + QA |
| R4 | Analysis is perceived as investment advice or as a signal service | Medium | Critical | Research/education framing, no personalized recommendations, no performance claims, counsel review, disclaimers at decision points. | Legal + product |
| R5 | 13F/CUSIP ticker mapping error causes a wrong trade or wrong research | High (Phase 2) | High | Reviewed CUSIP map, manual confirmation, unmapped positions excluded, visible provenance, no auto-execution. | Data |
| R6 | Billing double-charges or grants entitlements from a client redirect | Medium | High | Webhook-authoritative entitlements, idempotency keys, reservation ledger, replay tests, reconciliation job. | Backend |
| R7 | Cross-tenant data exposure | Low | Critical | Mandatory ownership filters, authz tests per endpoint, RLS where available, security review. | Security |
| R8 | Provider outage or rate limit during market hours | High | Medium | Cache, backoff, circuit breaker, status banner, retry with preserved inputs, no credit charge. | Backend |
| R9 | Prompt injection via filings, headlines, or user text | Medium | High | Treat external content as data, no tools in narrative calls, delimiters, output validation, no secret access. | AI + security |
| R10 | Model cost makes the plan unprofitable | Medium | High | Token budgets per plan, cost per analysis metric, cheaper model fallback, cache unchanged analyses. | Product + AI |
| R11 | SVG chart interaction degrades at high bar counts | Low | Medium | Custom SVG avoids a charting dependency; 300-bar windows verified. Add a 5,000-bar performance and accessibility test before depth grows. | Frontend |
| R12 | Accessibility debt found late | Medium | Medium | Design tokens with measured contrast, axe in CI, keyboard tests from M1, manual audit in M8. | Frontend |
| R13 | Derived or delayed data presented as current | Medium | High | Store delay and as-of; enforce copy rules; UI test that "Live" never appears without entitlement proof. | Product |
| R14 | Free-tier abuse | Medium | Medium | Server-side rate limits, email verification, per-IP and per-account quotas, anomaly alerts. | Backend |
| R15 | Legal entity, tax, and payment availability in the merchant country | Medium | High | Confirm Stripe merchant country before build; alternative provider; accountant review. | Finance |
| R16 | Key-person dependency on the original author's method | Medium | Medium | Document the method in the repo; independent tests; no copied prompt persona. | Product |
| R17 | Stale NYSE calendar after 2027 | High (later) | Medium | Replace with maintained calendar data and an explicit unknown-year state. | Backend |
| R18 | PDF parsing failures on PTR layouts (Phase 3) | High | Low | Fixtures per layout, human fallback, mark parse confidence, never silently drop rows. | Data |

## 2. External dependencies

| Dependency | Used for | Failure behavior | Contract needed |
| --- | --- | --- | --- |
| Market-data provider | Bars, quotes, instrument metadata | Timeframe disabled or analysis fails with data_unavailable | Commercial license, SLA, rate limits, attribution, caching terms |
| AI model provider | Narrative and copilot | Deterministic report remains; narrative marked unavailable | Data processing terms, retention, regional processing, cost cap |
| Auth provider | Identity, sessions, email | Sign-in unavailable; status page | DPA, uptime, export/delete |
| Stripe | Payments, invoices, tax | Checkout unavailable; existing access preserved | Merchant account, tax handling, webhook reliability |
| Hosting (web, API, worker) | Runtime | Degraded or down | SLA, region, backups |
| Managed Postgres | Source of truth | Read-only or down; incident | Backups, PITR, encryption |
| Redis | Cache, rate limits, jobs | Degrade to slower paths; jobs pause | Persistence policy |
| Error tracking / telemetry | Operations | Blind spots; local logs still work | DPA, PII scrubbing |
| Email delivery | Verification, reset, alerts | Sign-up friction; retry | Deliverability, DPA |
| SEC EDGAR | Phase 2 13F, XBRL, 8-K | Feature unavailable | Fair-access User-Agent, rate limit |
| House Clerk | Phase 3 PTRs | Feature unavailable | Public records terms |
| OpenFIGI | CUSIP mapping | Unmapped positions excluded | API terms, rate limits |

## 3. Legal and compliance checklist

Must be completed before public launch:

- Entity formation and jurisdiction.
- Terms of service, privacy policy, cookie policy.
- Investment-advice boundary analysis with qualified counsel.
- Risk disclosure placement and wording.
- Data-provider attribution and redistribution terms.
- AI provider terms, data retention, and cross-border transfer.
- Consumer protection and subscription cancellation rules.
- Refund policy and failed-payment handling.
- Record retention for billing and audit.
- Marketing claim review: no accuracy, return, or edge claims.
- Accessibility statement (optional but recommended).
- Incident response and breach notification plan.

The product must not:

- Personalize recommendations without an advice license.
- Claim predictive accuracy or validated edge.
- Imply that a 13F holding is current.
- Present simulated results as real performance.
- Use urgency or dark patterns to sell subscriptions.

## 4. Decisions requiring approval

| # | Decision | Recommendation | Why it blocks work |
| --- | --- | --- | --- |
| D1 | MVP market scope | US-listed stocks and ETFs only | Determines provider, sessions, metadata, and chart behavior |
| D2 | Market-data provider and annual budget | Choose a provider with written commercial display rights; budget $3k-$12k/year initially | Cannot build bars, quotes, or search without it |
| D3 | Execution in MVP | None. Risk calculator and proposals only | Removes broker, auth, and regulatory scope |
| D4 | Auth and database vendor | Supabase (Postgres + Auth) or Neon + Auth.js | Determines schema, RLS, and migration workflow |
| D5 | Payments | Stripe, subject to merchant-country confirmation | Determines billing implementation |
| D6 | AI provider and per-analysis cost ceiling | One provider, hard ceiling $0.35 blended | Determines credit pricing and prompts |
| D7 | Pricing and credit weights | Free 5 credits, Pro $29/60, Elite $79/200 (hypothesis) | Blocks billing UI and plan gates |
| D8 | Chart library | Resolved for M3: custom SVG candlestick with no third-party chart package; revisit only if measured interaction targets fail at larger windows. | Chart milestone unblocked without a new license or dependency |
| D9 | Brand and domain | New brand, not "trader-skill" | Blocks design and legal copy |
| D10 | Data retention and deletion windows | Soft delete 30 days, ledger 7 years pseudonymized | Blocks schema and privacy policy |
| D11 | Hosting region | US or EU based on target users and provider terms | Blocks infrastructure and DPA |
| D12 | Whether 13F copy is Phase 2 | Yes, Phase 2 after the workspace retains users | Keeps MVP focused |
| D13 | Analytics/telemetry consent | First-party, minimal, no trading data sold | Blocks analytics implementation |
| D14 | Whether to keep the MIT skill pack public | Keep it; the SaaS is a separate product | Affects brand and community, not code |

## 5. Assumptions that need validation

- Users will pay for structured analysis rather than another chart.
- A 30-second analysis is fast enough to feel interactive.
- The target user trusts AI more when the evidence and limits are visible.
- US equities/ETFs are enough for the first cohort.
- AI cost per report can stay under $0.35 at the chosen depth.
- The selected provider's history is sufficient for 1W structure.
- Free-tier limits are enough to demonstrate value without abuse.

Each assumption should get a test in beta, with a written result.

## 6. Kill criteria

Stop or pivot if, after private beta:

- Fewer than 25% of activated users generate a second analysis within 14 days.
- More than 5% of reports are reported as wrong or unsupported.
- Blended cost per analysis exceeds 35% of the plan's per-analysis revenue.
- The data license cannot be obtained at a viable price.
- Legal counsel concludes the intended positioning is regulated advice in the
  target jurisdiction and the product cannot be restructured to avoid it.
