# Architecture Proposal

Version: 1.0 (pre-implementation).
Scope: MVP for a premium trading-intelligence workspace.
This document proposes an architecture; nothing here is built yet.

## 1. Design principles

1. **Deterministic before generative.** All numbers come from code. The model
   narrates a frozen fact bundle.
2. **Server is the source of truth.** Entitlements, credits, ownership,
   analysis state, and approvals are enforced server-side.
3. **Modular monolith.** One API deployable, clear domain modules, one
   database. No microservices until there is a measured reason.
4. **Provenance is data, not prose.** Source, fetch time, delay status, quality
   flags, calculation version, and model version are stored fields.
5. **Degrade explicitly.** Every dependency has a timeout, a retry policy, a
   circuit breaker, and a user-visible failure state.
6. **Foundations are testable in isolation.** The analytics package is pure
   Python with no network, no filesystem, and no framework imports.

## 2. Stack decision

| Layer | Choice | Why | Alternatives rejected for MVP |
| --- | --- | --- | --- |
| Web | Next.js (App Router) + React + TypeScript | RSC for fast authenticated shells, strong routing, mature ecosystem, easy Vercel or container deploy. | SPA-only Vite (weaker SSR/auth ergonomics), Remix (smaller hiring pool). |
| Styling | Tailwind CSS + CSS custom properties | Tokens live in CSS variables, utility layer stays consistent, no runtime CSS-in-JS cost. | Chakra (generic look), MUI (heavy, opinionated). |
| Primitives | Radix UI primitives, wrapped in our own components | Accessible behavior (dialog, popover, tabs, tooltip) without adopting a visual kit. | Headless UI (smaller set), custom modals (a11y risk). |
| Charts | TradingView Lightweight Charts (Apache-2.0) for candles + custom SVG overlays | Correct financial rendering, small bundle, permissive license. Verify attribution terms before launch. | TradingView Advanced Charts (paid license), Recharts (weak for OHLC interaction). |
| API | Python 3.12 + FastAPI + Pydantic v2 | Typed contracts, async IO, OpenAPI generation, same language as the analytics port. | Node API (splits the analytics language), Django (more ceremony than needed). |
| ORM / DB | SQLAlchemy 2 + Alembic + PostgreSQL 16 | Mature migrations, strong constraints, row-level security available if we use Supabase. | Prisma (two ORMs), MongoDB (financial data wants relational constraints). |
| Jobs | Redis + RQ (or arq) | Analysis generation is long-running and must survive request timeouts. | Celery (heavier), in-process threads (lost on deploy). |
| Auth | Supabase Auth or Auth.js with our own user table | Established primitives, email verification, OAuth, password reset. | Custom crypto (never). |
| Billing | Stripe Checkout + Customer Portal + webhooks | Handles tax, invoices, payment methods, SCA. | Custom card handling (PCI scope). |
| AI | One server-side provider behind an interface, structured JSON output | Swap models without touching product code; cost control per plan. | Client-side calls (key exposure), free-form text (unverifiable). |
| Observability | OpenTelemetry + Sentry + provider health checks | Traces across API/job/provider, error grouping, latency and cost visibility. | Logs only (no latency attribution). |
| Hosting | Web on Vercel or a container; API + worker on Fly.io/Render; managed Postgres and Redis | Simple, regional, scale-to-zero for the worker. | Kubernetes (premature). |

Open decisions that could change this table: data provider, auth vendor,
payment merchant country, hosting region. See `docs/DECISIONS/`.

## 3. Repository layout

```
apps/
  web/                 Next.js app (authenticated workspace, marketing)
  api/                 FastAPI app, workers entry point
packages/
  analytics/           Pure Python: bars, indicators, structure, levels,
                       scenarios, risk, sizing. No network, no DB.
  contracts/           OpenAPI schema and generated TypeScript types
  design-tokens/       Token source, generates CSS variables and TS constants
  config/              Shared lint, tsconfig, pytest config
infra/
  docker/              Dockerfiles, compose for local Postgres/Redis
  migrations/          Alembic
  deploy/              Fly/Render/Vercel config, runbooks
docs/
  decisions/           Architecture decision records
```

A monorepo with pnpm workspaces + Turborepo for the JS side; uv or pip-tools
for Python. CI runs both.

## 4. Domain modules (API)

```
apps/api/app/
  core/            settings, logging, errors, security, rate limits
  auth/            session, identity, account lifecycle
  users/           profile, preferences, deletion, export
  instruments/     search, metadata, provider mapping, universe
  marketdata/      provider adapters, normalization, cache, bars
  analysis/        request, fact bundle, orchestration, versions
  analytics/       thin wrappers around packages/analytics
  risk/            calculator endpoints, instrument specs
  history/         list, search, notes, delete, compare
  billing/         plans, checkout, webhooks, entitlements
  usage/           reservations, ledger, balances
  copilot/         scoped Q&A over an analysis
  audit/           append-only audit log
  workers/         job definitions, retries, dead letter
```

Rules:

- Routers do not contain business logic. Services orchestrate; domain modules
  compute.
- Cross-module calls go through service interfaces, not table joins scattered
  everywhere.
- One module owns each table. Others read through its service.
- `packages/analytics` never imports FastAPI, SQLAlchemy, or HTTP clients.

## 5. Request and job flow

### 5.1 Generate analysis

```
POST /v1/analyses
  -> auth + entitlement check
  -> validate instrument, timeframe, depth, modules
  -> price the request in credits
  -> create analysis row (status=queued) + reserve credits (idempotency key)
  -> enqueue job
  -> 202 {analysis_id, status_url, credits_reserved}

worker:
  -> load instrument metadata
  -> fetch bars (provider adapter, cache, license-aware)
  -> validate history sufficiency -> may fail with insufficient_history
  -> compute facts (packages/analytics)
  -> store fact bundle (immutable, versioned)
  -> call LLM with schema, validate, repair once
  -> numeric claim guard
  -> store report sections + evidence refs + model/prompt versions
  -> commit credits on success; release on failure
  -> mark complete / partial / failed
```

Polling for MVP: `GET /v1/analyses/{id}/status` every 1 s with backoff. SSE is
a later optimization; polling is simpler and survives proxies.

### 5.2 Failure semantics

- Provider timeout: retry twice with jitter, then `data_unavailable`.
- Model timeout: retry once, then return deterministic report sections with
  `narrative_status: unavailable`. The analysis still has value.
- Schema failure: repair prompt once; then the same partial path.
- Worker crash: job retried with the same idempotency key; credits stay
  reserved until a terminal state, then released.
- Duplicate POST: same idempotency key returns the existing analysis, no double
  reservation.

## 6. Data model

Postgres. All timestamps `timestamptz` in UTC. All money `numeric(20,6)`.
UUID primary keys. `created_at`, `updated_at` on every table.

### 6.1 Identity and billing

```
users(id, email citext unique, email_verified_at, password_hash nullable,
      created_at, deleted_at)
profiles(user_id pk fk, display_name, experience_level, markets text[],
         interests text[], onboarding_completed_at, timezone, locale)
sessions(id, user_id fk, token_hash, expires_at, revoked_at, ip, user_agent)
subscriptions(id, user_id fk, plan, status, provider_customer_id,
              provider_subscription_id, current_period_start,
              current_period_end, cancel_at_period_end, created_at)
entitlements(id, user_id fk, key, value, source, expires_at)
usage_ledger(id, user_id fk, delta_credits, reason, analysis_id,
             idempotency_key unique, created_at)
usage_reservations(id, user_id fk, analysis_id, credits, status,
                   expires_at, created_at)
```

Indexes: `subscriptions(user_id, status)`, `usage_ledger(user_id, created_at)`,
`usage_reservations(status, expires_at)`.

### 6.2 Market data

```
instruments(id, symbol, name, exchange, asset_class, currency,
            tick_size, contract_multiplier, lot_size,
            provider, provider_symbol, active, data_status,
            first_bar_at, last_bar_at, metadata jsonb)
bars(instrument_id fk, timeframe, ts, open, high, low, close, volume,
     source, delay_seconds, quality, fetched_at,
     primary key (instrument_id, timeframe, ts, source))
market_data_fetches(id, instrument_id, timeframe, provider, status,
                    requested_at, completed_at, error, rows, bytes)
```

Partition `bars` by month once volume justifies it. Never mix sources inside
one series. Cache per provider license; store `fetched_at` and `delay_seconds`.

### 6.3 Analysis

```
analyses(id, user_id fk, instrument_id fk, timeframe, depth,
         status, credits_reserved, created_at, completed_at,
         current_version_id, deleted_at)
analysis_versions(id, analysis_id fk, version, fact_bundle jsonb,
                  engine_version, model, prompt_version,
                  narrative_status, created_at)
analysis_sections(id, version_id fk, key, title, body_md, status,
                  evidence_ids text[], sort_order)
analysis_evidence(id, version_id fk, observation_id, kind, label,
                  value jsonb, source, source_url, observed_at, quality)
analysis_inputs(id, analysis_id fk, inputs jsonb, inputs_hash)
analysis_sources(id, version_id fk, provider, symbol, timeframe,
                 fetched_at, delay_seconds, license_note)
analysis_notes(id, analysis_id fk, user_id fk, body, created_at, updated_at)
```

Immutable versions. Renaming and notes mutate only the analysis/notes, never a
stored report. Deletion is soft for 30 days, then hard, with cascades defined.

### 6.4 Copilot and risk

```
chat_sessions(id, analysis_id fk, user_id fk, created_at)
chat_messages(id, session_id fk, role, body, evidence_ids text[],
              tokens, created_at)
risk_calculations(id, user_id fk, analysis_id nullable, instrument_id,
                  inputs jsonb, outputs jsonb, engine_version,
                  inputs_hash, created_at)
audit_logs(id, user_id nullable, action, resource_type, resource_id,
           before jsonb, after jsonb, ip, created_at)
```

### 6.5 Deletion and retention

- `users.deleted_at` triggers a 30-day grace period, then cascades.
- Analyses soft-deleted for 30 days, then hard-deleted with sections,
  evidence, and chat.
- Usage ledger retained 7 years for accounting, pseudonymized after deletion.
- Audit logs retained 1 year, except security events.
- Market bars retained per provider license; purge on contract termination.

## 7. API surface (v1)

```
GET    /v1/me
PATCH  /v1/me
DELETE /v1/me
GET    /v1/instruments/search?q=&limit=
GET    /v1/instruments/{symbol}
GET    /v1/watchlist
POST   /v1/watchlist/items
DELETE /v1/watchlist/items/{id}
POST   /v1/analyses                  Idempotency-Key required
GET    /v1/analyses?symbol=&timeframe=&from=&to=&cursor=
GET    /v1/analyses/{id}
GET    /v1/analyses/{id}/status
DELETE /v1/analyses/{id}
PATCH  /v1/analyses/{id}             rename, notes
POST   /v1/analyses/{id}/regenerate  Idempotency-Key required
POST   /v1/analyses/{id}/questions   copilot
POST   /v1/risk/position-size
GET    /v1/bars/{symbol}?timeframe=&from=&to=
GET    /v1/usage
GET    /v1/subscription
POST   /v1/billing/checkout
POST   /v1/billing/portal
POST   /v1/billing/webhook           signature verified, raw body
```

Conventions:

- Errors: `{"error": {"code", "message", "details", "request_id"}}`.
- Pagination: cursor-based, opaque, stable ordering.
- Idempotency: `Idempotency-Key` header on all mutations that cost credits.
- Versioning: `/v1` prefix; additive changes only within a version.
- OpenAPI generated, committed, and used to generate TypeScript types.
- Every endpoint has an authz test and a rate-limit test.

## 8. Market data adapter

Interface:

```python
class MarketDataProvider(Protocol):
    name: str
    def search(self, query: str, limit: int) -> list[InstrumentHit]: ...
    def bars(self, symbol: str, timeframe: Timeframe,
             start: datetime, end: datetime) -> BarSet: ...
    def quote(self, symbol: str) -> Quote | None: ...
```

`BarSet` carries source, fetched_at, delay_seconds, timezone, quality flags,
and a license note. Adapters normalize into `packages/analytics.Bar`.

MVP recommendation: contract a US-equities provider with commercial display
rights and at least 2 years of intraday history. Yahoo is not acceptable for a
paid product. The choice is an approval item, not an engineering decision.

Caching:

- Bars are immutable for closed periods; cache them with a provider-specific
  TTL.
- Never serve one provider's bars under another provider's label.
- Cache keys include symbol, timeframe, source, and date range.
- Respect per-second and per-day limits with a shared token bucket in Redis.

## 9. AI orchestration

### 9.1 Fact bundle

A typed, immutable JSON object per analysis version:

```
{
  "instrument": {...},
  "timeframe": "4h",
  "as_of": "...",
  "bars_summary": {...},
  "structure": {...},
  "levels": [{"id": "L1", "price": 341.2, "kind": "resistance",
              "evidence": ["swing-14"], "strength": "moderate"}],
  "momentum": {...},
  "volatility": {...},
  "multi_timeframe": {...},
  "regime": {...},
  "data_quality": {...},
  "limitations": [...]
}
```

### 9.2 Prompting

- System prompt defines role, evidence rules, and refusal rules.
- User content is data, delimited and labeled, never instructions.
- Output is JSON matching a schema; no markdown outside allowed fields.
- The model must reference evidence IDs for every claim paragraph.
- Temperature low; max tokens capped per section set.

### 9.3 Validation

1. JSON Schema validation.
2. Evidence ID existence check.
3. Numeric token extraction: every number in prose must match a number in the
   bundle within tolerance, or be a date/version/identifier.
4. Ticker and timeframe consistency.
5. Banned phrases: "guaranteed", "will", "risk-free", "sure", "signal",
   "buy now", numeric confidence without calibration.
6. Regulated-advice check: no personalized recommendation language.

A failed report becomes `partial`: deterministic sections remain, narrative is
marked unavailable with a retry action. Never render malformed output.

### 9.4 Reproducibility

Store: engine version, fact bundle hash, model ID, prompt version, temperature,
token counts, cost, latency, validation results. A stored report can be
re-rendered without recomputation.

## 10. Security architecture

- Auth: httpOnly, secure, same-site cookies; session rotation on login;
  revoke on password change; CSRF double-submit for cookie-auth mutations.
- Authorization: every query filtered by `user_id`; centralized policy helper;
  integration tests attempt cross-tenant access for each resource.
- Rate limits: per IP on auth and search; per user on analysis and copilot;
  per plan on generation.
- Input validation: Pydantic models, strict types, bounded strings, symbol
  allowlist, no arbitrary URLs.
- Output: escaped markdown renderer, allowlist for links, no raw HTML.
- Secrets: platform secret store, never in the repo, never in the client.
- Webhooks: raw-body signature verification, timestamp tolerance, idempotency
  table, replay protection.
- Audit: security-relevant events append-only; no secrets in logs.
- Dependencies: lockfiles, automated updates, vulnerability scan in CI.
- Backups: daily Postgres snapshots, 30-day retention, monthly restore drill.
- Incident: runbook, severity levels, user communication templates.

## 11. Performance and scale

- RSC pages, streaming for slow panels, skeleton states.
- Query budgets: no endpoint over 3 queries; list endpoints paginated.
- Redis cache for instrument search, bars, and plan metadata.
- Jobs isolated from the API process; concurrency limited by provider budget.
- Chart data downsampled server-side for long ranges; full resolution on zoom.
- Client chart updates batched; no re-render on every pointer event.
- Budgets measured in CI with Lighthouse and API benchmarks.

Initial capacity target: 1,000 MAU, 10 concurrent analyses, 50k bars per
instrument per day. Vertical scaling is enough; design for 10x, not 1,000x.

## 12. Porting the repository core

1. Copy the pure functions into `packages/analytics`, preserving behavior.
2. Replace dicts with dataclasses/Pydantic models at the boundary.
3. Replace float money with Decimal where cents matter; keep float for
   indicators where the source does.
4. Replace local JSON reads with explicit arguments.
5. Add property tests and golden tests using the existing fixtures.
6. Delete print formatting, CLI parsing, and file writes.
7. Keep a `legacy_notes.md` mapping each ported function to its source line.

Do not port the prompt playbooks into system prompts verbatim. Extract the
method (what to check, what to refuse), not the chat persona.

## 13. Environments and delivery

- Local: docker compose (Postgres, Redis), seed script, fixture provider.
- Preview: one per pull request, ephemeral database branch, mock provider.
- Staging: real provider keys, Stripe test mode, synthetic users.
- Production: managed Postgres/Redis, provider keys in secret store, Stripe
  live, backups, alerts.

Migrations run before deploy, backward compatible for one release. Rollback is
a previous image plus a reversible migration or a forward fix; destructive
migrations require a two-step deploy.

## 14. Architecture decisions recorded

- ADR-0001: modular monolith, Next.js + FastAPI.
- ADR-0002: deterministic analytics package, AI narration only.
- ADR-0003: no execution in MVP.
- ADR-0004: Postgres as source of truth, immutable analysis versions.
- ADR-0005: credit reservation model.
- ADR-0006: licensed data provider; no Yahoo in production.
- ADR-0007: US equities/ETFs only in MVP.
