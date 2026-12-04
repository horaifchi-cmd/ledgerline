# UX Blueprint

Version: 1.0 (pre-implementation).
Scope: MVP navigation, page hierarchy, journeys, states, responsive behavior.

## 1. Sitemap

```
/                         marketing (optional at beta; can redirect to app)
/sign-in
/sign-up
/forgot-password
/reset-password
/verify-email
/onboarding               welcome -> experience -> markets -> interests
/app                      authenticated shell
  /app/overview
  /app/analysis           empty state: pick an instrument
  /app/analysis/[symbol]  workspace
  /app/history
  /app/history/[id]       report detail (same component as analysis result)
  /app/settings
    /app/settings/profile
    /app/settings/data-sources
    /app/settings/security
  /app/billing
  /app/help
```

Only shipped destinations appear in navigation. No dead links, no "coming
soon" badges in the primary nav. Deferred features stay out until built.

## 2. Navigation model

Desktop (>= 1024 px):

- Persistent left rail, 240 px, collapsible to 64 px icon rail.
- Groups: Workspace (Overview, Analysis, History), Account (Settings, Billing,
  Help).
- Instrument search lives at the top of the rail and opens a command palette
  (Cmd/Ctrl+K).
- Plan and usage meter pinned at the bottom of the rail.
- Main content max-width 1280 px, 32 px gutters; analysis uses full width.

Tablet (768-1023 px):

- Icon rail by default, expandable drawer.
- Search becomes a top-bar button opening the same palette.

Mobile (< 768 px):

- Top bar: symbol/context, search icon, overflow menu.
- Bottom tab bar: Overview, Analysis, History, Account.
- Analysis page is chart-first; sections become collapsible.
- No hover-only actions; all row actions in an explicit menu.

## 3. Primary journeys

### J1: New user to first report

1. Sign up with email. Verify email.
2. Onboarding: three skippable steps with progress and "Skip for now".
3. Overview with sample analysis card labeled "Sample data" and a primary
   "Analyze a market" action.
4. Search "AAPL", choose the instrument.
5. Workspace opens with default 1D timeframe and Standard depth. Cost shown as
   "1 credit" next to the button.
6. Generate. Inline progress with named stages: fetching data, computing
   structure, writing report. Cancel is available before the model call.
7. Report: summary visible immediately; sections below; evidence drawer on the
   right on desktop, bottom sheet on mobile.
8. "Save analysis" prompts a name prefilled "AAPL, 1D, 3 Dec".
9. Confirmation toast with a link to History.

Time budget: under 4 minutes including verification.

### J2: Revisit and add a note

1. Overview "Recent analyses" row, or History.
2. Open a saved report. Header shows data as-of, generated at, version, plan.
3. Add a note in the right context panel. Autosave with a clear saved state.
4. "Regenerate" warns that a new version will be created and costs credits.
5. Version selector appears only when more than one version exists.

### J3: Risk sizing

1. From the report, "Size a position" opens the risk panel with the instrument
   prefilled and the entry defaulting to the last close (labeled as a
   convenience, not a recommendation).
2. User enters balance, risk %, stop.
3. Results update deterministically; no server round trip needed for the
   arithmetic preview, but the saved calculation is server-computed and
   versioned.
4. Missing contract metadata shows a clear block: "Cannot size this instrument
   safely: contract size is missing."
5. Save to analysis or copy a summary.

### J4: Hit the limit and upgrade

1. Generate with 0 credits. Modal explains the limit, reset date, and the
   exact cost.
2. "See plans" opens Billing. No countdown timers, no fake scarcity.
3. Checkout in Stripe. Return shows "Activating your plan" until the webhook
   confirms. Never show success before verification.
4. Usage meter updates with the new allowance.

### J5: Data failure

1. Provider returns an error or insufficient history.
2. The report is not created; the user sees what failed, which symbol and
   timeframe, when it was tried, and a retry action.
3. Credits are shown as released.
4. If the model fails but data succeeded, deterministic sections render with
   "Narrative unavailable" and a retry that does not re-charge.

## 4. Page-by-page blueprint

### 4.1 Overview

Goal: answer "what should I do next" in under five seconds.

Hierarchy:

1. Greeting with first name, date, market session status (open/closed/pre/
   post) with timezone and "delayed" note when applicable.
2. Primary action: large "Analyze a market" button, with a secondary
   "Continue where you left off" when a draft exists.
3. Watchlist: compact table, symbol, last, change, as-of, remove/favorite.
   No sparkline unless data is real and timestamped.
4. Recent analyses: 4 rows, symbol, timeframe, status, saved state, time.
5. Usage: plan, credits remaining, reset date, upgrade only if relevant.
6. Empty state: sample analysis card clearly labeled, three suggested symbols
   labeled "Examples".

States: loading skeleton for each panel; provider outage banner; no watchlist;
no history; past-due subscription; rate-limited analysis.

Mobile: stacked cards, watchlist horizontally scrollable only if necessary
(prefer 5 rows), primary action sticky at the bottom of the viewport.

### 4.2 Instrument search

Goal: find a supported instrument and confirm data availability before
committing.

- Command palette overlay, 640 px desktop, full-screen sheet mobile.
- Input with 200 ms debounce, recent searches, keyboard navigation.
- Result: symbol, name, exchange, asset class, data status chip, delayed chip.
- Unsupported result is visible but disabled with the reason ("Not covered by
  your data plan"), not hidden.
- Empty query shows recent and watchlist, not a fake list of "popular" stocks.
- No market data is shown in the palette except a clearly labeled quote if the
  provider permits it.

### 4.3 Analysis workspace

Goal: one screen where a trader can understand the setup and its evidence.

Desktop layout (>= 1280 px):

```
+-----------------------------------------------------------------------+
| Instrument header: AAPL  Apple Inc.  NASDAQ  $341.27  +0.8%  Delayed  |
| as of 2026-12-03 15:59 ET  Source: <provider>  [1D] [4H] [1H] ...      |
+---------------------------------------------+-------------------------+
| Chart (60-65% width, 420-520 px)            | Context panel (35-40%)  |
| candles, volume, levels, scenario zones     | Regime, key stats,      |
| crosshair, tooltips, range controls         | evidence strength,      |
|                                             | data quality            |
+---------------------------------------------+-------------------------+
| Report sections, max 72ch per column, evidence refs inline             |
+-----------------------------------------------------------------------+
```

- Header never scrolls away without a compact sticky version.
- Timeframe control is a segmented control with disabled states and reasons.
- Depth control (Standard/Deep) shows credit weight.
- Generate button disabled when a job is running; shows stage progress.
- Report sections: Executive summary, Regime, Structure, Key levels,
  Momentum, Multi-timeframe, Scenarios, Risk notes, Evidence, Uncertainty.
- Sections collapse; the summary and risk are open by default.
- Scenario cards are side-by-side desktop, stacked mobile, each with
  conditions, evidence, invalidation, and limitations.
- Every claim's evidence opens a drawer with the source, timestamps, values,
  and calculation method.
- Copilot is a side panel, not the main canvas; suggested questions are
  analysis-specific.

Mobile:

- Compact header (symbol, price, change, status).
- Chart first, 280-340 px tall, pinch/zoom, no horizontal page overflow.
- Controls in a sticky bar: timeframe, depth, generate.
- Sections as accordions; evidence as bottom sheet; copilot as full-screen
  sheet.
- Limit initial render to summary and chart; lazy-load the rest.

States:

- Loading: skeleton chart frame and section skeletons, not a blank canvas.
- Analyzing: progress stages with elapsed time; cancel before model call.
- Partial: deterministic sections visible, narrative unavailable, retry.
- Error: cause, what was preserved, retry, no fake data.
- Insufficient history: timeframe disabled with required vs available bars.
- Data delayed: explicit chip and timestamp, never "Live".
- Rate limited / credits: inline explanation and next step.

### 4.4 History

Goal: find and reopen prior research quickly.

- Header with count, search, filter chips (symbol, timeframe, date, saved).
- Table desktop: name/symbol, timeframe, created, status, version, notes icon,
  actions menu.
- Cards mobile: symbol, timeframe, time, status, overflow menu.
- Bulk selection is out of MVP.
- Delete: confirmation with name and version count, soft delete, undo toast.
- Empty: explanation plus "Start an analysis".
- No results: distinguish "no analyses yet" from "no matches for these
  filters" with a clear reset.

### 4.5 Report detail

- Same renderer as the workspace result; no duplicated implementation.
- Immutable version banner.
- Sticky mini-header with instrument, timeframe, as-of, version selector.
- Notes panel, copilot panel, risk panel as tabs on desktop; stacked on mobile.
- Print/export is post-MVP, but the page must print legibly without extra work.

### 4.6 Settings

Sections: Profile, Preferences (timezone, locale, reduced motion, density),
Data sources (provider and status, read-only for MVP), Security (password,
sessions, sign out everywhere), Danger zone (delete account).

- Every destructive action requires typing the account email or a confirmation
  dialog with consequences spelled out.
- Session list shows device, location (coarse), last active, revoke.
- No settings that do not work.

### 4.7 Billing and usage

- Current plan card: name, price, renewal date, status.
- Usage: credits used, remaining, reset date, ledger of recent consumption.
- Plans comparison: three columns, feature differences only, no dark patterns.
- Payment method and invoices through Stripe portal.
- Failed payment: banner with a fix action and grace period.
- Cancel: two steps, explains access until period end, no retention maze.

### 4.8 Auth screens

- Centered card, max 400 px, product mark, one primary action.
- Inline validation on blur, not on every keystroke.
- Password visibility toggle, caps-lock hint, autocomplete attributes.
- Error messages do not reveal whether an email exists.
- Rate-limit state with a retry time.
- Email verification and reset screens have clear expiry messaging.

### 4.9 Onboarding

- Three steps, one question per screen, progress indicator, skip everywhere.
- Experience: Beginner / Intermediate / Advanced.
- Markets: US stocks, ETFs, (future options disabled with "not yet").
- Interests: technical structure, risk management, fundamentals, news.
- Final screen: "Your workspace is ready" with a single CTA to Overview.
- No account questionnaire, no phone number, no trading history.

## 5. State matrix

Every data surface must define:

| State | Treatment |
| --- | --- |
| Loading | Skeleton matching final layout; no spinner-only pages. |
| Empty | Explanation, primary action, optional clearly labeled sample. |
| Error | What failed, what is preserved, retry, support link. |
| Partial | Render what exists, mark the rest unavailable with a reason. |
| Disabled | Visible reason and how to enable. |
| Permission denied | Explain the required plan or role, no dead end. |
| Rate limited | Reset time, what still works, no infinite retry. |
| Delayed data | Chip, timestamp, source, "not for order timing". |
| Insufficient history | Required vs available, alternate timeframe suggestion. |
| Analysis in progress | Stages, elapsed, cancel before model call. |
| Analysis failed | Cause class, credits released, retry. |
| Subscription limit | Cost, balance, reset, upgrade path. |

## 6. Responsive rules

- Breakpoints: 360, 768, 1024, 1280, 1536.
- No horizontal scroll at 360 px, including tables (switch to cards).
- Charts resize with container; no fixed pixel width.
- Touch targets >= 44x44 px; 8 px minimum separation.
- Sticky actions never cover content; safe-area insets honored.
- Modals full-screen on mobile; drawers from the bottom.
- Tab order follows visual order; focus trapped in dialogs; Esc closes.

## 7. Accessibility acceptance

- All interactive elements reachable and operable by keyboard.
- Focus visible at 2 px minimum, 3:1 against adjacent colors.
- Headings form a logical outline; landmarks used.
- Charts have a "View as table" alternative and a text summary.
- Status uses icon/text plus color, never color alone.
- Live regions announce analysis progress and completion.
- Form errors associated with inputs via aria-describedby.
- Respect prefers-reduced-motion; no auto-playing motion.
- Contrast verified against the design tokens.

## 8. Copy rules

- Say "analysis" and "observations", never "signals" or "calls".
- Say "as of" with a timestamp for every market value.
- Say "delayed" when delayed; never "live" without entitlement proof.
- Say "cannot be estimated" when inputs are missing.
- Never promise returns, accuracy, or outcomes.
- Never use urgency or scarcity in upgrade copy.
