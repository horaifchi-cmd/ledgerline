# Ledgerline — premium trading intelligence

A research workspace for US-listed equities: deterministic structure first, a
narrative only where every number can be traced to an evidence id. No order
path, by design.

**Current state: M6 history, notes, versions, comparison, and export (fixture build).**
The workspace is wired to a PostgreSQL reference universe with persisted
profiles, watchlists, search, route protection, an append-only usage ledger,
server-persisted synthetic OHLCV bars for five timeframes, and versioned,
evidence-linked analysis reports. Users can title, annotate, regenerate,
compare, export, soft-delete, and restore stored analyses without overwriting an
older version. Optional model narration is validated against the frozen fact
bundle and fails closed to the deterministic report. There is no licensed market
feed, no real identity provider, no billing connection, and no AI provider
configured yet, so narration currently reports `unavailable` rather than
inventing prose. Every price, bar, and report shown in the app is synthetic and
delayed.

- **Bars and chart:** 300 persisted synthetic OHLCV bars per symbol and
timeframe (6,000 per symbol), five timeframes (1D, 4H, 1H, 30m, 15m), a
30s instrument/timeframe/limit cache, an authenticated read endpoint, a
candlestick chart with volume and SMA 20/50, crosshair readout, visible-range
pan/zoom/reset, support/resistance overlays, provenance and freshness labels,
an accessible table containing every visible bar, and explicit
insufficient-history and outage states.
- **Deterministic reports:** generating at a symbol, timeframe, and depth
  persists a versioned fact bundle with rule-based sections, evidence ids,
  conditional scenarios, limitations, and reproducible input/output hashes.
  Replaying identical inputs returns the same hashes. There is no target price,
  no probability, and no advice.
- **Narration boundary:** an optional OpenAI-compatible provider receives a
  serialized fact bundle inside explicit delimiters. Output must pass a strict
  JSON schema, evidence-existence checks, supported-number matching, ticker and
  timeframe consistency, banned-advice checks, and markup rejection. One repair
  attempt is allowed; timeouts, malformed output, schema failures, and numeric
  mismatches degrade to the deterministic sections. Model, prompt version,
  latency, tokens, and cost are stored per version. A 50-report seeded corpus
  exercises the validator and a sampled review finds zero unsupported numbers.
- **Copilot:** `POST /v1/analyses/{id}/copilot` answers only from that stored
  analysis. It cites evidence ids, refuses advice and forecasts, rejects markup,
  ignores out-of-scope questions, and never calls a model or charges credits.
  Responses are labelled deterministic and synthetic.
- **History and notes:** the archive filters by query, symbol, timeframe, depth,
  and status with cursor pagination and an explicit trash view. Analyses can be
  renamed, annotated with version-aware notes, regenerated under new settings,
  compared by section and evidence diff, exported as deterministic Markdown
  when `features.export` is granted, soft-deleted, and restored. Regeneration
  appends an immutable version and charges once; it never edits the old report.

## AI research note

Off by default. To turn it on, copy the AI block from `apps/api/.env.example`
into `apps/api/.env`, set `AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, both token
rates and `AI_MONTHLY_BUDGET_USD`, apply the new migration
(`python -m app.seed_dev`), and start the API with `npm run api:dev`.

```bash
cd apps/api
ENV_FILE=.env .venv/bin/python -m app.tools.measure_narration --runs 10   # billed
ENV_FILE=.env .venv/bin/python -m pytest -q tests/test_live_narration.py  # billed
ENV_FILE=.env .venv/bin/python -m app.tools.narrate_version <version_id>  # demo data, billed
```

Run the live test against a test database: the suite writes to `DATABASE_URL`.

## Sign-in

Google (OpenID Connect with PKCE) or an email carrying a 6-digit code and a
single-use link; no passwords. Five wrong guesses burn a code. Mail goes through
`EMAIL_PROVIDER=console`, `resend`, or `smtp` (for example Gmail).
The first sign-in creates a Free account (5 credits a month, 10 watchlist names,
1D Basic reports). The browser reaches the API's `/v1/auth/*` routes through the
web origin, and both end in the same signed session cookie as before. Settings are
listed in `apps/api/.env.example`. Apply `migrations/0004_auth.sql` and `0005_login_codes.sql` with
`python -m app.seed_dev`. With `EMAIL_PROVIDER=console` the link prints in the API
console. The demo account works only with `DEMO_MODE=true` on both services.

Before going public: put the web app behind a host that sets `X-Forwarded-For`
(the per-IP limit depends on it), write the Terms and Privacy pages, and note that
mail scanners which open links can use up a sign-in link. `npm run build && npm run
test:e2e` runs the end-to-end sign-in test.

## Run it locally

Requirements: Node 22+, Python 3.12+.

```bash
# Web
npm --prefix apps/web ci
cp apps/web/.env.example apps/web/.env.local
# Put a real 32+ character secret in SESSION_SECRET:
#   openssl rand -hex 32
npm run dev
```

```bash
# API, in a second terminal
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.in
export DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:55432/ledgerline'
export SESSION_SECRET="$(openssl rand -hex 32)"
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

PostgreSQL 16 is required. The checked-in portable build lives in `.dev`; start
it and apply the schema, demo seed, and reference universe with:

```bash
.dev/postgres/bin/pg_ctl -D .dev/pgdata -o "-p 55432 -k /tmp/llpg" -l .dev/postgres.log start
cd apps/api && .venv/bin/python -m app.seed_dev
```

`SESSION_SECRET` must match the value in `apps/web/.env.local`; both sides sign
and verify the same demo cookie.

Open <http://127.0.0.1:3000> and sign in (see Sign-in above). For the demo
account, set `DEMO_MODE=true` for both services.

The API docs are at <http://127.0.0.1:8000/docs>. Bind both services to
loopback only.

## What is running now

- **Shell and routes:** overview, instrument search, analysis workspace,
  analyses library, history, settings, billing, sign-in, 404.
- **Route protection:** `proxy.ts` redirects unauthenticated requests to
  `/sign-in?next=…`; the session is an HMAC-SHA256 signed cookie with a
  seven-day lifetime. The API re-resolves the signed identity against the
  database on every account read and returns 401 when no account exists.
- **Reference data:** twenty US-listed stocks and ETFs in PostgreSQL,
  server-side debounced search with relevance ordering, type filters, a 30s
  cache, and a 60/min per-session bucket. Every surface labels quotes synthetic
  and delayed.
- **Persisted workspace:** default watchlist add/remove/reorder with plan caps,
  profile timezone/timeframe/depth/risk limits validated on both sides, usage
  aggregates from an append-only ledger, and honest empty states.
- **Deterministic chart math:** SMA 20/50, RSI 14 (Wilder), ATR 14, pivot
detection, clustered levels, regime votes, and scenario drafts. The
calculations are real; the input bars are not a market feed.
- **Read-only API:** health, meta, demo user, usage, profile, instrument search,
watchlists, bars, and analyses. The bars endpoint returns `insufficient_history`
below 260 stored bars and `bars_unavailable` / `bars_inconsistent` rather
than estimating or mixing sources. `POST /v1/analyses` persists a deterministic
report and charges credits once after storage; `GET /v1/analysis/{symbol}`
returns the same report preview without persisting or charging.
- **PostgreSQL 16 baseline:** users, profiles, sessions, subscriptions,
  entitlements, instruments, bars, immutable analyses and versions, evidence,
  notes, chat, watchlists, append-only usage ledger, reservations, audit log.

## What is deliberately absent

- No licensed market data. Yahoo and Stooq are not acceptable foundations for a
commercial product, and no vendor is integrated. Bars are generated from a
deterministic fixture and are not suitable for trading decisions.
- No real auth. The demo cookie is a stub; identity (D3) is an open decision.
- No payments or Stripe checkout. Credit figures are fixture values; the
  append-only ledger schema is the design, not a live balance.
- No live AI narration provider. M5 narration is implemented and fail-closed,
  but with no configured OpenAI-compatible provider every stored report carries
  a deterministic fallback. M6 history, notes, comparison, soft delete/restore,
  and Markdown export are built; the billing portal (M7) is not. Reports are
  deterministic rules over fixture bars unless a validated narrative is
  explicitly generated by a configured provider.
- No broker connection, order ticket, or execution of any kind.
- No mobile app, options, futures, crypto, or forex.

## Verify

```bash
npm test                       # token contrast, market clock, series, web, API
npm run typecheck
npm run build
```

The API suite runs inside `apps/api/.venv`; see `apps/api/README.md`.
CI runs typecheck, tests, and a production build on every push and pull
request.

## Layout

| Path | Purpose |
| --- | --- |
| `apps/web` | Next.js 16 App Router application |
| `apps/api` | FastAPI fixture service and PostgreSQL migrations |
| `packages/design-tokens` | CSS custom properties, the single source of truth |
| `packages/fixtures` | Synthetic instrument snapshot, shared by web and API |
| `tests` | Token contrast tests |
| `docs` | Audit, requirements, architecture, UX, methodology, pricing, roadmap, risks, ADRs |

## Read the blueprint

1. [Repository audit](docs/REPOSITORY_AUDIT.md)
2. [Product requirements](docs/PRODUCT_REQUIREMENTS.md)
3. [Architecture proposal](docs/ARCHITECTURE_PROPOSAL.md)
4. [UX blueprint](docs/UX_BLUEPRINT.md)
5. [Design system](docs/DESIGN_SYSTEM.md)
6. [Analytics methodology](docs/ANALYTICS_METHODOLOGY.md)
7. [Testing strategy](docs/TESTING_STRATEGY.md)
8. [Pricing and billing](docs/PRICING_AND_BILLING.md)
9. [Roadmap](docs/ROADMAP.md)
10. [Risks and dependencies](docs/RISKS_AND_DEPENDENCIES.md)
11. [Decision records](docs/DECISIONS/)
12. [Visual summary](docs/blueprint.html)

## Still to decide

Market-data provider and budget (D1), auth vendor (D3), Stripe merchant country
and tax (D6), hosting region (D7), AI provider and budget (D8), charting
license (D10), and pricing validation (D11). These are tracked in
`docs/RISKS_AND_DEPENDENCIES.md`.

M3, M4, M5, and M6 are complete in fixture form: server-persisted bars, five
timeframes, the candlestick/volume chart, versioned deterministic reports with
evidence ids and reproducible hashes, an evidence-bound narration boundary with
a strict validator, a scoped copilot with citations, and an archive that can
save, find, annotate, regenerate, compare, export, delete, and restore analyses
without losing an old version. Production still requires a licensed feed and
written redistribution rights (D1); until then every chart and report is
explicitly synthetic and delayed. No AI provider is configured, so stored
reports expose the deterministic fallback rather than invented prose. A licensed
provider and budget remain open decisions (D8).
