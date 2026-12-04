# Ledgerline API (M6)

FastAPI service over the PostgreSQL reference universe, synthetic quotes,
server-persisted synthetic OHLCV bars, versioned deterministic analysis reports,
optional evidence-bound narration, an analysis archive with notes, regeneration,
comparison, Markdown export, soft delete and restore, and a deterministic
analysis copilot. No licensed market-data vendor, real identity provider, AI
provider, or billing connection is wired. The contract is stable so the web workspace can render the
same fact bundle the engine computes. Narration is fail-closed: without a
configured OpenAI-compatible provider it returns `unavailable` and the
deterministic sections are unaffected.

## Run

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.in -c constraints.txt
export DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline'
export SESSION_SECRET="$(openssl rand -hex 32)"
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Bind to loopback only. CORS is restricted to local web origins unless
`WEB_ORIGINS` overrides it. The API reads process environment only; it does not
load `apps/web/.env.local`.

## Local database

The checked-in portable build lives in `.dev/postgres`. Start it, then apply the
schema, demo seed, and reference universe with the idempotent helper:

```bash
.dev/postgres/bin/pg_ctl -D .dev/pgdata -o "-p 55432 -k /tmp/llpg" -l .dev/postgres.log start
cd apps/api
export DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline'
.venv/bin/python -m app.seed_dev
```

`psql` is not part of the portable build. The helper applies
`migrations/0001_init.sql`, `migrations/0002_m6_history.sql`, and
`seeds/demo.sql` through psycopg.

## Narration

`AI_PROVIDER=anthropic` uses the official SDK; `openai-compatible` uses chat
completions. Every billed call is written to `ai_spend`
(`migrations/0003_ai_spend.sql`). See `.env.example` for the settings. The API
loads a `.env` file only when `ENV_FILE` names it. Limits: the monthly check
precedes each call, so one request can overshoot; a timed-out call returns no
usage and is counted only against a request limit; a free provider
(`AI_FREE_TIER=true`) is priced at 0 and bounded by `AI_MONTHLY_REQUEST_LIMIT`; the per-user generation lock covers one process.

## Endpoints

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| GET | `/v1/health` | none | Service and DB probe; `engineConnected: true` with engine and method versions |
| GET | `/v1/meta` | none | Snapshot, disclaimer, universe size, provider state |
| GET | `/v1/me` | cookie | Demo account resolved from PostgreSQL |
| GET | `/v1/usage` | cookie | Append-only ledger aggregate |
| PATCH | `/v1/profile` | cookie | Timezone, timeframe, depth, risk limits |
| GET | `/v1/instruments?q=&type=&limit=` | cookie | Reference universe search, 60/min |
| GET | `/v1/instruments/{symbol}` | cookie | 404 when unknown or inactive |
| GET | `/v1/instruments/{symbol}/bars?timeframe=&limit=` | cookie | 5 timeframes, 30-500 bars, provenance + freshness |
| GET | `/v1/watchlists` | cookie | Default watchlist and ordered items |
| POST | `/v1/watchlists/items` | cookie | Add by symbol; idempotent; 409 at plan cap |
| DELETE | `/v1/watchlists/items/{symbol}` | cookie | Remove an item |
| PUT | `/v1/watchlists/order` | cookie | Replace order; 409 when the set differs |
| DELETE | `/v1/watchlists/items` | cookie | Clear the default watchlist |
| POST | `/v1/analyses` | cookie + `Idempotency-Key` | Persist a deterministic report; 1/3/8 credits by depth; 409 `insufficient_history`; 402 `insufficient_credits`; 403 entitlement |
| GET | `/v1/analyses?q=&symbol=&timeframe=&depth=&status=&includeDeleted=&cursor=&limit=` | cookie | Filterable archive, newest first, cursor paginated |
| GET | `/v1/analyses/{id}` | cookie | Stored analysis with all versions, notes, sections, and evidence |
| PATCH | `/v1/analyses/{id}` | cookie | Rename the display title only |
| DELETE | `/v1/analyses/{id}` | cookie | Soft delete; retained and restorable |
| POST | `/v1/analyses/{id}/restore` | cookie | Restore a soft-deleted analysis |
| GET | `/v1/analyses/{id}/notes` | cookie | Notes scoped to the analysis |
| POST | `/v1/analyses/{id}/notes` | cookie | Append an annotation to the latest stored version |
| POST | `/v1/analyses/{id}/regenerate` | cookie + optional `Idempotency-Key` | Append an immutable version; charge once after storage |
| GET | `/v1/analyses/{id}/compare?from=&to=` | cookie | Section and evidence diff between version numbers |
| GET | `/v1/analyses/{id}/export.md` | cookie + `features.export` | Deterministic Markdown attachment |
| GET | `/v1/analysis/{symbol}?timeframe=&depth=` | cookie | Deterministic preview; no persistence, no credit charge |
| POST | `/v1/analyses/{id}/copilot` | cookie | Analysis-scoped deterministic answer with evidence citations; refuses advice and forecasts; no model call, no credit charge |

Quotes and bars are synthetic fixtures. Every quote is labelled `delayed` and
`dataStatus: fixture`; bar responses carry `provider`, `source`,
`label: "Synthetic sample bars"`, `delayed`, `adjusted`, `asOf`, `ingestedAt`,
and a freshness block with `status: "synthetic"`. `selectable` is false when
no verified provider mapping exists.

Reports carry `schemaVersion`, `engineVersion`, `methodVersion`, `inputHash`,
`outputHash`, facts, rule-based sections with evidence ids, conditional
scenarios with invalidation and what-would-change notes, and limitations. The
same instrument, timeframe, depth, and bar window produce the same hashes on
re-run. Reports contain no target prices, probabilities, or advice. The
optional `narrative` block is present only after strict validation; otherwise it
records `unavailable` and leaves every deterministic section intact. The copilot
answers only from the stored evidence index and never calls a model.

History is owner-scoped and excludes soft-deleted analyses unless
`includeDeleted=true`. Regeneration never mutates an earlier report: it appends a
new version with copied sections and evidence, a new hash pair, and at most one
ledger charge. Notes attach to the latest stored version and stay readable after
a new version. Compare reports only changed, added, and removed section and
evidence ids. Markdown export is server-generated and carries the synthetic-data
and no-advice labels; it is gated on `features.export` and returns 403 otherwise.

## Tests

```bash
.venv/bin/python -m pytest -q
```

Tests run against a live local PostgreSQL and cover search relevance, bar
normalization and OHLCV invariants, DST and session-slot handling, timeframe
validation, cache keys, provenance and freshness contracts, watchlist authz
and limits, profile validation, deterministic engine fixtures and golden
hashes, idempotent analysis persistence, evidence integrity, entitlement
enforcement, credit reservation and charge, insufficient-history states,
narrative schema and numeric guard, injection and advice rejection, repair,
timeout, unconfigured-provider fallback, cost ceiling, the 50-report seeded
validation corpus, the analysis-scoped copilot, archive filters and cursor
pagination, owner-scoped notes, version immutability, one-charge regeneration,
equivalence replay, comparison, soft delete/restore, and entitlement-gated
export.

`requirements.in` installs `packages/analytics` as an editable local workspace
dependency, so a fresh virtualenv resolves the engine without extra steps.

## Schema

`migrations/0001_init.sql` is the PostgreSQL 16 baseline: users, profiles,
sessions, subscriptions, entitlements, instruments, bars, analyses, immutable
analysis versions and evidence, notes, chat, watchlists, an append-only usage
ledger, reservations, and audit logs. `migrations/0002_m6_history.sql` adds the
editable analysis title, `updated_at`, and `deleted_at` with partial indexes for
the archive and trash views. `seeds/demo.sql` is local-only and must never run
against production.
