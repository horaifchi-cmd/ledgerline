# Repository Audit — trader-skill

Status: pre-implementation audit for the premium trading-intelligence SaaS.
Audit date: 2026-12-03.
Repository: https://github.com/Jakeschincariol/trader-skill
Branch audited: `main`, last push 2026-10-14, 2,300 stars, MIT license.
Method: the GitHub tree (121 entries) plus all eleven Python scripts, all
eleven `SKILL.md` playbooks, the README, and the test files were read through
the raw file API. Tests were not executed and no live external calls were
made, because this audit ran without a local checkout. Every claim below is
tied to a file and, where useful, a line number.

## 1. Executive verdict

The repository is a high-quality **agent skill pack**, not a SaaS backend and
not a trading system. It contains eleven self-contained skills, each made of a
`SKILL.md` playbook plus one standard-library Python script that reads public
data, computes deterministic results, and writes JSON files into a local
`trader/` folder. There is no server, no database, no authentication, no
billing, no UI, no charting, no AI orchestration, no scheduler, and no order
placement.

**The most important finding for scoping:** the repository contains no
technical-analysis engine. There are no candlestick charts, no RSI, MACD, ATR,
moving averages, Bollinger bands, swing detection, support/resistance levels,
market-regime classification, multi-timeframe alignment, scenario generation,
or historical OHLCV ingestion. A search of all eleven scripts for those terms
returns nothing. The only market data the code fetches is a current quote
(Yahoo chart JSON or Stooq CSV) for alerts. The analytical core the SaaS needs
for its main screen is therefore **net-new work**, not a refactor.

What is genuinely valuable and reusable:

- The deterministic calculations: position sizing, pre-trade risk checks,
  tax-lot arithmetic, rebalancing, screening, and the NYSE session clock.
- The data ingestion patterns: SEC 13F information tables, SEC XBRL company
  facts, SEC submissions and 8-K feeds, House Clerk PTR indexes and PDFs.
- The safety model: every script writes proposals or prints a report; the only
  order path is a human yes against a fingerprinted ticket, and even that path
  does not talk to a broker.
- The analytical caveats: 13F lag, long-only US-listed scope, share-class
  handling, wash-sale limits, and the explicit refusal to predict prices.

What cannot be reused as-is:

- File-based state under `trader/` (single-user, no locking, no tenancy).
- CLI/print output and exit codes as the only interface.
- The per-skill duplicated helpers (JSON IO, money formatting, ticket
  fingerprinting, TIF/type constants, HTTP fetching) spread across ten scripts.
- Hardcoded market calendars limited to 2026-2027.
- The implicit assumption that a host agent (Claude) supplies reasoning,
  scheduling, brokerage integration, and user interaction.

Commercial blockers that must be solved before launch:

- Yahoo Finance chart and RSS endpoints are unofficial and not licensed for a
  commercial product; Stooq answered 404 when the author wrote the skill.
- No entitlement, rate-limit, or cost-control layer exists.
- No legal review, disclaimers beyond documentation, or advice-boundary design.
- No observability, backups, migrations, or incident plan.

Bottom line: **build the SaaS around the calculations, not on top of the
scripts.** Port the deterministic core into a typed Python package with the
existing fixtures as golden tests. Replace every file read/write with a
service boundary. Throw away the CLI and prompt layers. Do not treat the
repository as a backend.

## 2. What the repository actually contains

| Area | Files | Verified behavior |
| --- | --- | --- |
| Skill playbooks | 11 `SKILL.md` | Trigger phrases, steps, caveats, safety block. 65 KB of prose. |
| Python tools | 11 scripts | 5,859 lines total, standard library only, except optional `pdftotext`. |
| Fixtures | 40+ files under `tests/fixtures` | Real-shaped 13F XML, Yahoo JSON/CSV, PTR text, XBRL, feeds. |
| Tests | 12 test modules + helper | Offline unit tests and repository-invariant tests. |
| Plugin metadata | `.claude-plugin/marketplace.json`, `plugin.json` | Claude Code plugin install; skills point at `./`. |
| Packaging | none | No `pyproject.toml`, no requirements file, no console entry points. |
| CI/CD | none | No `.github`, no lint, type check, coverage gate, or release. |

Line counts of the tools:

```
trader-copycat/edgar13f.py   1033
trader-alerts/alerts.py       597
trader-tax/lots.py            568
trader-pelosi/ptr.py          567
trader-analyst/facts.py       549
trader-broker/ticket.py       499
trader-budget/size.py         484
trader-news/news.py           447
trader-risk/check.py          385
trader-rebalance/rebalance.py 320
trader-screener/screen.py     311
```

## 3. Capability audit, skill by skill

### 3.1 trader-copycat (13F reverse engineering)

Verified:

- `find` matches a bundled list of 23 filers (name, person, aliases, CIK) and
  can search EDGAR company search with `--sec` (`edgar13f.py:191-213`).
- `filings` reads `data.sec.gov/submissions/CIK##########.json` and lists
  original `13F-HR` and amendments `13F-HR/A`, newest first
  (`edgar13f.py:218-233`).
- `holdings` downloads the filing folder, finds the information-table XML,
  parses `infoTable` rows, aggregates manager split rows by CUSIP, PUT/CALL,
  and share type, and computes each position's percent of the 13F
  (`edgar13f.py:292-370`).
- `diff` compares two quarters by `(CUSIP, put_call)` and classifies NEW,
  SOLD OUT, ADDED, TRIMMED, UNCHANGED (`edgar13f.py:600-631`).
- `copy` renormalizes chosen weights to 100, supports `--top`, `--min-pct`,
  `--exclude`, share-class combining, and writes `trader/targets.json`
  (`edgar13f.py:634-674, 996-1028`).
- Ticker mapping order: user overrides, bundled share-class CUSIP map, SEC
  company tickers by normalized name, optional OpenFIGI lookup. Unresolved
  names are skipped or flagged `check_ticker` (`edgar13f.py:373-598`).
- Pre-2023 filings are multiplied by 1000 because SEC values changed from
  thousands to dollars on 2023-01-03 (`edgar13f.py:277-283`).
- The SEC requires a real name and email in the User-Agent; the tool refuses
  to call SEC without one and rejects the placeholder
  (`edgar13f.py:86-97, 134-135`).

Limitations:

- 13F only, XML era only. Filings before mid-2013 are plain text and are not
  supported (`edgar13f.py:267-270`).
- Amendments are detected and reported, but not merged into the holdings.
- The issuer-name to ticker heuristic is best effort; CUSIP collisions and
  renamed issuers can mis-map. The `check_ticker` flag is a warning, not a
  resolution.
- Values are quarter-end reported values, not current prices and not cost
  basis. Weights are relative to the reported 13F, not the manager's total
  capital.
- Combining share classes (GOOG + GOOGL) is a product decision that changes
  what is bought; the source data does not tell you the manager's intent.

Reuse verdict: **port the parser and mapping pipeline.** Keep fixtures as
golden tests. Add an instrument master, a reviewed CUSIP map, amendment merge,
and a provenance record per row.

### 3.2 trader-budget (position sizing)

Verified:

- Pure, offline allocation. Cash buffer comes off the top; weights are
  renormalized; any weight above `max_position_pct` is pinned at the cap and
  the excess is redistributed iteratively; slices below `min_order_usd` are
  dropped; rounding is conservative (total rounded down, remainder to the
  largest uncapped position) (`size.py:143-231`).
- Whole-share mode floors each slice then buys one share at a time for the
  stock furthest below target while cash and the cap allow
  (`size.py:234-255`).
- Writes Alpaca-shaped proposals with numeric fields as strings, never places
  an order (`size.py:44-55, 347-388`).
- Idle cash is reported, not hidden.

Limitations:

- No commission, spread, FX conversion, or tax awareness in sizing.
- Contract specifications are absent; this is an equity/ETF cash-account model.
- Prices are optional and caller-supplied; there is no quote freshness check.
- No partial fills, no existing positions, no lot selection. It sizes a new
  buy basket.

Reuse verdict: **port as-is into the deterministic engine**, with Decimal
money, typed inputs, and explicit instrument metadata.

### 3.3 trader-risk (pre-trade checks)

Verified:

- Validates order shape: exactly one of `qty` or `notional`, positive numbers,
  known type and TIF, notional only on market/day, limit/stop price required,
  extended hours restrictions, advanced-order warning (`check.py:149-187`).
- Rejects options unless enabled, non-ticker symbols, blocked tickers,
  orders under minimum or over maximum, positions over the cap, buys that
  breach the cash buffer or need margin, and sells larger than the held
  position unless shorting is enabled (`check.py:189-259`).
- Checks duplicates in the batch and orders already placed today, plus a
  daily order count limit (`check.py:261-272`).
- Simulates PASS orders sequentially so the batch is evaluated as a portfolio,
  not one order at a time (`check.py:230-294`).
- Fingerprints each exact order with SHA-256 over the Alpaca-shaped fields
  (`check.py:75-80`).

Limitations:

- All state comes from caller-supplied JSON. There is no server-side source of
  truth, no account sync, no buying-power check against a broker.
- The "placed today" state is written by the broker skill, which never places
  anything; it records human decisions only.
- No volatility, correlation, sector concentration, liquidity, or gap risk.
- Assumes USD and long cash equities.

Reuse verdict: **port the rule engine.** It is the best-tested safety asset in
the repository and maps directly to a server-side pre-trade check. Add
server-side account state and idempotency.

### 3.4 trader-broker (ticket and explicit yes)

Verified:

- Generates Alpaca `place_stock_order` arguments, prints a plain-language
  ticket, and requires a reply that starts with yes, contains no question mark,
  no batch words, no doubt words, no other ticker, and no mismatched number
  (`ticket.py:157-183`).
- Only shows READY when trader-risk passed **this exact fingerprint today**
  (`ticket.py:201-226`).
- Records approvals, declines, results, and fills in local state
  (`ticket.py:352-440`).
- No network code at all. It cannot place an order.

Limitations:

- The "execution" is a string of JSON for a host agent to pass to an external
  MCP brokerage connector. The SaaS cannot rely on that boundary.
- Local JSON state has no concurrency control, no signatures, and no tenant
  isolation.
- Natural-language yes parsing is a UX nicety, not an authorization control.

Reuse verdict: **reuse the fingerprint and approval-state design; discard the
language parser as an auth mechanism.** In the SaaS, approval must be an
authenticated server action bound to a server-generated order version.

### 3.5 trader-tax (lots, wash sales, harvesting)

Verified:

- FIFO, HIFO, and specific-lot selection over `trader/portfolio.json`
  (`lots.py:165-215`).
- Long-term if sold more than one year after acquisition; anniversary logic
  handles leap years (`lots.py:123-133`).
- Wash-sale check across other lots, planned buys in `orders.json`, and
  recorded loss sales within 30 days before or after, with GOOG/GOOGL and
  BRK.A/BRK.B treated as one family (`lots.py:231-267, 43-45`).
- Harvest candidates filtered by minimum loss and percent, optionally written
  as proposals (`lots.py:286-333`).
- Realized gains ledger and year-to-date total (`lots.py:334-374`).

Limitations:

- Cannot see IRA, spouse, or other-broker accounts, which count for wash sales
  under US rules. The tool says so.
- No tax rates, no jurisdiction logic, no wash-sale basis adjustment beyond
  disallowance arithmetic.
- Not tax advice, and the UI must never imply otherwise.

Reuse verdict: **port later, not in MVP.** High liability, narrow audience,
and it needs account aggregation to be correct.

### 3.6 trader-analyst (XBRL fundamentals)

Verified:

- Resolves ticker to CIK through SEC company tickers, reads company facts,
  builds quarters from reported durations of 80-100 days, keeps the latest
  filing when a period is restated, derives Q4 as annual minus the three
  quarters, and computes revenue, margins, net income, diluted EPS, and
  year-over-year growth (`facts.py` docstring and functions).
- Finds the latest earnings release (EX-99 of the newest 8-K item 2.02) and
  the latest 10-Q/10-K.
- Writes `trader/metrics.json` for the screener.

Limitations:

- Revenue concept selection varies by industry; banks and insurers can be
  blank. Derived Q4 EPS is approximate. No segment data, guidance, or
  adjustments.
- It reports numbers; it does not interpret quality of earnings.

Reuse verdict: **port for the fundamentals panel and screener seed data.**
Keep "derived" labels visible.

### 3.7 trader-screener (rules and ranking)

Verified:

- Reads JSON or CSV metrics, applies `> >= < <= == != between in "not in"`
  rules with `missing` behavior, ranks passing companies by weighted
  min-max scores, and explains every pass/fail (`screen.py:112-262`).
- Optional P/E and earnings yield from supplied prices.
- Exit codes distinguish pass, none, and bad input.

Limitations:

- No survivorship-bias handling, no universe definition, no point-in-time
  fundamentals. Ranking is relative to the input file, not the market.
- No sector neutralization, liquidity filter, or corporate-action handling.

Reuse verdict: **port after MVP.** It is a thin, testable rules engine, but it
needs a licensed universe and point-in-time data to be credible.

### 3.8 trader-rebalance (drift and proposals)

Verified:

- Values holdings at supplied prices, computes account value including cash,
  renormalizes targets over the stock sleeve, enforces the per-stock cap,
  trades only names outside the band, sells first, scales buys to available
  cash above the buffer, skips small trades, and caps large ones
  (`rebalance.py:124-232`).
- Untracked holdings are listed and left alone unless `--sell-untracked`.

Limitations:

- Prices are caller-supplied. No lots, no taxes, no transaction costs, no
  partial fills. It is a planning calculator.

Reuse verdict: **port after MVP**, together with portfolio import.

### 3.9 trader-alerts (quotes and NYSE clock)

Verified:

- Delayed quotes from Yahoo chart JSON or Stooq CSV, one request per ticker
  with a 0.5 s pause, optional `--offline` fixture directory.
- Alert rules: above, below/stop, percent move from previous close, opening
  bell. Rings once, persists state, supports rearm and reset.
- NYSE calendar for 2026-2027, including holidays and 1:00 p.m. early closes;
  DST handled in code; outside those years it reports the calendar as unknown.

Limitations:

- Yahoo and Stooq are not licensed data feeds. The tool itself says quotes are
  delayed and not for order timing.
- Hardcoded calendar expires after 2027.
- No push notifications; a scheduled host agent runs the check.

Reuse verdict: **reuse the session-calendar logic and alert semantics; replace
the quote source entirely.** The calendar should move to a maintained library
or a versioned table with an explicit "unknown year" state.

### 3.10 trader-news (headlines and 8-Ks)

Verified:

- Yahoo Finance headline RSS per ticker and SEC company Atom feed for 8-K by
  default, with tag extraction, important-item flags (2.02, 5.02, 2.06, 3.01,
  4.02, 1.03, 1.05), and per-ticker relevance.
- Deduplicates via local state, keeps 30 days, supports `--all`, `--json`,
  `--dry-run`, and offline fixtures.
- SEC calls require the User-Agent and are paced.

Limitations:

- RSS headlines are leads, not verified facts; the playbook correctly says to
  open and read the story. The tool cannot do that itself.
- Yahoo RSS is unofficial and may change or block.
- No full-text extraction, no paywall handling, no sentiment scoring (by
  design).

Reuse verdict: **port the SEC 8-K monitor first** (licensed, authoritative),
and treat headlines as an optional, replaceable provider.

### 3.11 trader-pelosi (House PTRs)

Verified:

- Reads the House Clerk annual financial disclosure ZIP, parses the index XML,
  filters PTRs by member and date, downloads individual PDFs, and optionally
  converts them with `pdftotext -layout`.
- Parses PTR text into rows with asset, transaction type, date, amount range,
  and owner; tracks seen DocIDs so each filing alerts once.
- Uses `subprocess.run` with an argument list, not a shell, so the PDF path is
  not shell-injectable (`ptr.py:337-345`). ZIP members are read in memory, not
  extracted to disk (`ptr.py:93-101`).

Limitations:

- Requires the external `pdftotext` binary for parsed rows; without it, the
  user must read the PDF. This contradicts the otherwise "standard library
  only" story and must be handled as an optional system dependency.
- PTR amounts are ranges, filings are late by design (30-45 days), and House
  coverage only. Senate disclosures are a separate manual agreement.
- PDF layouts vary; the parser is heuristic and needs regression fixtures.

Reuse verdict: **port as a later research feature, not MVP.** It is a strong
differentiator but adds PDF parsing and public-figure sensitivity.

## 4. Cross-cutting findings

### 4.1 Architecture and maintainability

- **Monolithic per skill, duplicated across skills.** `read_json`, `money`,
  `fmt_qty`, order fingerprinting, TIF/type sets, and HTTP fetch logic are
  copied in several scripts. They will drift.
- **No types or schemas.** All data is untyped dicts and JSON. There is no
  Pydantic, dataclass, or schema validation at module boundaries.
- **No shared package.** Skills import nothing from each other, so "each skill
  reads what the last wrote" is a convention on JSON file shapes, not an
  enforced contract.
- **No packaging or versioning.** No `pyproject.toml`, no console scripts, no
  semantic version of the analytical method. Reports cannot reproduce which
  calculation version produced them.
- **No CI.** Tests exist but nothing runs them. No linting, formatting, type
  checking, dependency scanning, or secret scanning.
- **No migrations.** Not applicable today (no DB), but there is no schema
  history for the `trader/` JSON contract either.

### 4.2 Security

Verified positives:

- No secrets, tokens, or API keys in the repository.
- Broker keys are explicitly expected from environment variables or the
  Claude Desktop config, never the chat.
- No `eval`, `exec`, `pickle`, or dynamic import.
- No shell invocation with user input; `pdftotext` is called with an argument
  list and a fixed executable resolved via `shutil.which`.
- ZIP contents are read by name from memory, not extracted.
- All HTTP endpoints are fixed constants; there is no arbitrary URL fetch, so
  no SSRF surface in the tools.
- Local file paths are mostly fixed under `trader/`, with CLI overrides.

Risks:

- **Prompt injection is the host agent's problem.** The skills instruct an LLM
  to read web pages and filings. A malicious filing or headline could carry
  instructions. There is no content sanitization or trust boundary.
- **No authorization or tenancy at all.** Any user of the machine can read and
  write `trader/`. This is fine for a local skill, fatal for a SaaS.
- **No integrity on state.** `trader/state/*.json` can be edited by hand, so
  "approved today" is not a security control.
- **No dependency risk today** (stdlib only), but `pdftotext` is an
  unversioned system binary; its presence and version are not checked.
- **Data egress.** SEC and Yahoo receive tickers and IP; the User-Agent carries
  the user's name and email. A SaaS must not put a personal email in a shared
  User-Agent.

### 4.3 Reliability

- Sequential HTTP with small pauses; no retries with backoff, no circuit
  breaker, no cache. A transient failure aborts the command.
- No timeouts beyond 60 s on HTTP and 60 s on `pdftotext`.
- JSON state writes are not atomic (no temp file + rename), so a crash can
  truncate state.
- No structured errors for the host to branch on; exit codes and prose only.
- Calendar and holiday data expire; the code degrades explicitly, which is
  good, but a commercial product needs maintained data.

### 4.4 Performance

- Fine for one user on one machine. 13F and XBRL calls are a handful of
  requests. The heaviest path is a PTR PDF conversion.
- Not fine for multi-tenant SaaS: no shared cache, no request coalescing, no
  background queue, no per-provider rate budget, no cost accounting.
- No pagination or incremental fetches for large histories.

### 4.5 Data and licensing

| Source | Use | Status and risk |
| --- | --- | --- |
| SEC EDGAR submissions, 13F, XBRL, 8-K | Core fundamentals and holdings | Public filings. SEC fair-access policy requires a descriptive User-Agent and under 10 requests/second. Do not imply real-time. Redistribution of filings is generally allowed, but attribution and terms must be reviewed. |
| House Clerk PTR ZIP/PDF | Congressional disclosures | Public records. Amounts are ranges, filing is delayed. Public-figure data needs careful editorial framing. |
| Yahoo Finance chart JSON | Quotes | Unofficial, undocumented, and not licensed for commercial display or redistribution. **Cannot ship in a paid product without a license.** |
| Yahoo Finance headline RSS | News | Same problem: unofficial and unlicensed for commercial use. Replace with a licensed news API or link-only summaries. |
| Stooq CSV | Quotes | Free endpoint, answered 404 at authoring time, terms unclear. Not a commercial foundation. |
| OpenFIGI | CUSIP to FIGI | Free API with usage terms and rate limits; optional API key. Must be reviewed for commercial use and caching. |
| Charting library | UI | Must be selected on license: TradingView Lightweight Charts (Apache-2.0) is viable; TradingView Advanced Charts requires a paid license. |

The repository's MIT license covers the code. It does **not** grant rights to
market data, news, or third-party content the tools fetch.

## 5. Reuse matrix and disposition

| Component | Disposition | Target |
| --- | --- | --- |
| 13F parser, aggregation, diff, weights | Port with hardening | `packages/analytics/holdings` |
| Sizing allocation | Port nearly as-is | `packages/analytics/sizing` |
| Risk rule engine | Port and extend | `packages/analytics/risk` |
| Order fingerprint and approval state | Reuse design, reimplement server-side | `apps/api/approvals` |
| Tax lots and wash sales | Defer to Phase 3 | `packages/analytics/tax` |
| XBRL fundamentals | Port in Phase 2 | `packages/analytics/fundamentals` |
| Screener rules | Defer to Phase 2 | `packages/analytics/screener` |
| Rebalance planner | Defer to Phase 3 | `packages/analytics/rebalance` |
| NYSE clock and alert rules | Port calendar to maintained data; alert rules later | `packages/analytics/calendar` |
| News/8-K monitor | Phase 2, licensed news source | `apps/api/news` |
| House PTR parser | Phase 3, optional `pdftotext` | `packages/analytics/congress` |
| CLI renderers and exit codes | Discard | replaced by API and UI |
| `SKILL.md` playbooks | Keep as method source, not product copy | internal docs |
| JSON file state | Discard | Postgres |
| Host-agent brokerage handoff | Discard for MVP | no execution |

## 6. Recommended MVP scope

In scope:

1. Authentication, onboarding, account settings.
2. Instrument search over a licensed US-listed stock/ETF universe, watchlist.
3. Analysis workspace for one instrument and one timeframe, with candlestick
   chart, deterministic structure, levels, momentum, volatility, and risk.
4. Structured report with evidence and provenance; AI narration constrained to
   deterministic facts and validated against them.
5. Risk calculator (position size, stop distance, R multiple, fees).
6. Save, rename, note, revisit, delete, and version analyses.
7. Plans, credits, usage ledger, Stripe checkout and webhooks, server-side
   entitlement enforcement.
8. Operational baseline: logs, metrics, error tracking, backups, migrations,
   tests, accessibility, deployment.

Out of scope for MVP:

- Broker execution and automated trading (separate high-risk project).
- 13F copying, screener, portfolio analytics, journal, alerts, tax, Congress.
- Forex, gold, indices, crypto. The repository is US-equity-centric; adding
  asset classes multiplies data, session, and contract-spec complexity.
- Team workspaces, exports beyond CSV/PDF, mobile apps.

## 7. What must be true before we call it production

- A named commercial market-data provider with display rights is contracted.
- Security review: authz matrix, tenant isolation tests, rate limits, webhook
  signatures, secret management, dependency scanning.
- Deterministic engine has golden tests against the repository fixtures plus
  independent calculations.
- Every AI report passes schema validation and numeric-claim verification, and
  missing data is rendered as missing, never invented.
- Billing is server-authoritative, idempotent, and refund/cancel tested.
- Accessibility audit and responsive QA pass.
- Legal review of advice boundaries, disclaimers, terms, privacy, and data
  attribution is complete.

## 8. Audit limitations

- The tests were not executed in this environment. They are read-only evidence
  of intent, not proof of passing behavior.
- No live SEC, House Clerk, Yahoo, Stooq, or OpenFIGI calls were made. Endpoint
  behavior is taken from the code and the author's own notes.
- The README's historical examples (Berkshire Q2 2026 holdings, prices on
  2026-10-13) were not independently verified and must not be reused as
  marketing claims.
- Star count and last-push date are repository metadata, not quality evidence.
- The plugin manifests under `.claude-plugin/`, the remaining test modules,
  fixtures, and `share_classes.json` were listed but not read line by line. They
  are not treated as evidence for any capability claim.