# Design System Proposal

Version: 1.0.
Direction: hybrid premium fintech. A dark analytical workspace for the core
product; light or neutral surfaces for long-form documents, billing, and
settings where readability wins.

The palette below was checked for WCAG contrast. Ratios are measured, not
estimated. The source palette proposed in the brief was adjusted only where it
failed AA for normal text.

## 1. Color tokens

### 1.1 Surfaces and text (dark)

| Token | Value | Contrast on `--bg` |
| --- | --- | --- |
| `--bg` | #0B1017 |  |
| `--surface` | #151D28 |  |
| `--surface-raised` | #1B2634 |  |
| `--border` | #263344 | 1.32 on surface (non-text) |
| `--text` | #F4F6FA | 17.63 |
| `--text-secondary` | #9DA9B8 | 8.00 |
| `--text-muted` | #A7B4C4 | 9.06 |
| `--accent` | #5B8DEF | 5.91 |
| `--accent-text` | #8AB4F8 | 9.05 |

Rules:

- Body text uses `--text`; supporting text uses `--text-secondary`, which
  still passes AA (8.0).
- `--text-muted` is reserved for non-essential metadata, never for values a
  user must act on.
- `--border` is only a separator; it must not be the sole indicator of state.

### 1.2 Semantic status

| Token | Value | Contrast on `--bg` | Use |
| --- | --- | --- | --- |
| `--positive` | #7FCFB0 | 10.41 | gain text, success icon |
| `--negative` | #E08A8A | 7.42 | loss text, destructive icon |
| `--warning` | #D5A44B | 8.40 | delayed, caution |
| `--info` | #8AB4F8 | 9.05 | neutral notices |
| `--positive-solid` | #1D8C68 | white on it: 4.20 | filled badges only |
| `--negative-solid` | #B85B5B | white on it: 4.48 | filled destructive only |

Important: the brief's #1D8C68 and #B85B5B are valid as **fills**, but as text
on the dark background they measure 4.55 and 4.26. #B85B5B fails AA for normal
text. Use the text tokens above for numbers and labels.

Status is never color alone: pair with an icon or a word ("Delayed", "Blocked",
"+1.2%").

### 1.3 Light surface (settings, billing, documents)

| Token | Value | Contrast on #FFFFFF |
| --- | --- | --- |
| `--light-bg` | #F7F8FA |  |
| `--light-surface` | #FFFFFF |  |
| `--light-text` | #10161F | 18.3 |
| `--light-text-secondary` | #52606F | 7.1 |
| `--light-border` | #D8DEE6 | non-text |
| `--light-accent` | #2F62C9 | 6.3 |

The light theme uses the same spacing, type, and component geometry. It is not
a different product.

### 1.4 Accent interaction

- Primary button: `--accent` fill with **#0B1017 text** (5.91). White on
  #5B8DEF is 3.23 and fails AA; it is not allowed.
- Hover: #6E9BF2; active: #4F7FDD; focus ring: 2 px #8AB4F8 with 2 px offset.
- Disabled: 40% opacity plus `cursor: not-allowed`, never color alone.

## 2. Typography

- Family: Inter (licensed OFL), self-hosted through `next/font`, fallback
  system UI.
- Numerals: `font-variant-numeric: tabular-nums` on every price, percent,
  quantity, and timestamp.
- Mono: JetBrains Mono for identifiers, accession numbers, CUSIPs, and code.

Scale (1.25 ratio, 16 px base):

| Token | Size / line-height | Weight | Use |
| --- | --- | --- | --- |
| `display` | 40 / 48 | 600 | marketing, empty-state headline |
| `h1` | 32 / 40 | 600 | page title |
| `h2` | 24 / 32 | 600 | section |
| `h3` | 20 / 28 | 600 | card title |
| `body-lg` | 18 / 28 | 400 | report lead |
| `body` | 16 / 24 | 400 | default |
| `body-sm` | 14 / 20 | 400 | secondary |
| `label` | 13 / 16 | 500 | form labels, table headers |
| `caption` | 12 / 16 | 400 | timestamps, footnotes |

Rules:

- Never below 12 px. 12 px only for captions and timestamps.
- Body line length 60-72 characters; report columns max 72ch.
- No justified text. No all-caps except 11-12 px labels with 0.06em tracking.
- Weights: 400, 500, 600. No 700+ except the marketing display.

## 3. Spacing, radius, elevation

Spacing scale (4 px base): 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96.
Only these values. Component padding: 12/16; section gap: 32; page gutter:
24 mobile, 32 desktop; card gap: 16.

Radius: `--radius-sm` 6, `--radius` 10, `--radius-lg` 14, `--radius-pill` 999.
No 24 px "friendly" cards.

Elevation: one shadow token for overlays only
`0 12px 32px rgba(0,0,0,.35)`. Cards use borders, not shadows. No glass.

## 4. Grid and layout

- 12-column grid, 24 px gutter, max content 1280 px.
- Analysis uses a 2-column split (chart 3fr, context 2fr) that collapses to one
  column below 1024 px.
- Report prose is a separate 72ch column, not stretched across the viewport.
- Tables: sticky header, 44 px rows, numeric right-aligned, tabular numerals.

## 5. Components

Each component ships with: default, hover, focus-visible, active, disabled,
loading, error, success, empty (where relevant), and a documented keyboard
interaction.

### 5.1 Actions

- Button: primary, secondary, ghost, destructive, link. Sizes sm 32, md 40,
  lg 48. Loading replaces the label with a spinner and an accessible
  "Working..." label; the width does not jump.
- Icon button: 40x40 minimum, tooltip with label, aria-label required.
- Split button for "Generate" + "Options" (depth/timeframe presets).

### 5.2 Inputs

- Text, search, select, combobox, number, date range, textarea.
- Label above, help text below, error replaces help and sets
  `aria-invalid`.
- Number inputs: inputmode decimal, step from instrument tick size, no
  spinner-only interaction.
- Search: debounce 200 ms, loading indicator inside the field, "No results"
  distinct from "Type to search".

### 5.3 Data display

- Card: 16 px padding, 1 px border, optional header action.
- Stat: label, value, delta, as-of. Delta carries sign and color plus icon.
- Table: sortable headers with aria-sort, row actions in a menu, empty and
  error rows.
- Badge: neutral, positive, warning, negative, outline. Text or icon always.
- Tooltip: hover and focus, 400 ms delay, dismiss on Esc, not the only place
  for critical information.
- Data freshness indicator: dot + label + timestamp + source. States: live,
  delayed, end-of-day, historical, stale, unavailable.
- Risk indicator: label + reason + severity, never a bare red dot.
- Usage meter: used / total, reset date, warning at 80%, blocked at 100%.

### 5.4 Overlays

- Dialog: focus trap, initial focus, Esc, backdrop click optional, restore
  focus, `aria-labelledby`/`aria-describedby`.
- Drawer: right on desktop, bottom sheet on mobile, drag handle with a
  keyboard alternative.
- Command palette: Cmd/Ctrl+K, arrows, Enter, Esc, grouped results.
- Toast: 5 s, pause on hover, role status, max 3 stacked.

### 5.5 Analysis-specific

- Analysis section: title, status chip, body, evidence links, collapse control.
- Evidence ref: superscript marker buttons, never bare numbers; opens the
  evidence drawer to the specific observation.
- Scenario card: direction, conditions, evidence, invalidation, risks,
  limitations, and a "what would change this" line.
- Regime chip: defined categories plus "Insufficient evidence".
- Strength label: strong / moderate / weak / conflicting / insufficient, with
  a tooltip defining the rubric.

### 5.6 Charts

- Candles: up/down bodies follow the semantic tokens, but pattern and shape
  also differ.
- Grid: 1 px `--border` at 30% opacity; no chart junk.
- Crosshair: vertical + horizontal, price and time labels, keyboard
  navigable data points.
- Levels: dashed lines with labels placed to avoid overlap; each level has an
  evidence ref.
- Scenario zones: translucent bands, legend, hidden by default on mobile.
- Volume: secondary pane at 20% height, hidden if unavailable.
- Accessibility: "View as table" toggle that lists every bar in the current
viewport, most recent first; summary text names the visible range and count,
and the source label stays attached to the table.

## 6. Motion

- Durations: 120 ms micro, 180 ms transitions, 240 ms overlays.
- Easing: `cubic-bezier(.2,.7,.2,1)`.
- No infinite animation except a loading spinner and a subtle progress pulse.
- `prefers-reduced-motion: reduce` removes transforms and parallax, keeps
  opacity changes and progress text.
- Never animate prices in a way that implies real-time ticks.

## 7. Iconography

- One family, 1.5 px stroke, 20/24 px.
- Icons are never the only label for a destructive or irreversible action.
- Status icons: check, alert triangle, clock, x, info, lock.

## 8. Accessibility rules

- Contrast: text >= 4.5:1, large text >= 3:1, UI boundaries >= 3:1.
- Focus ring visible on every interactive element in both themes.
- Keyboard: all flows complete without a pointer; no focus traps outside
  dialogs.
- Screen readers: landmarks, headings, labels, live regions for analysis
  progress and credit changes.
- Charts: table alternative plus text summary.
- Errors: announced, associated with fields, and preserve input.
- Touch: 44 px targets, 8 px separation.
- Zoom: usable at 200%, no clipped content.
- Color independence: every status has text or icon.
- Motion: reduced-motion honored.

## 9. Content and number formatting

- Currency: `$1,250.00`, negative `-$84.20`, zero `$0.00`.
- Percent: `+0.84%`, `-2.1%`; never omit the sign for deltas.
- Large numbers: `$1.25B` with the exact value in a tooltip.
- Prices: instrument tick precision, never more decimals than the tick.
- Timestamps: local timezone with abbreviation, plus UTC in tooltips;
  relative time only within 24 h and always with an absolute fallback.
- Quantities: up to 4 decimals for fractional shares, trimmed.
- Units: label "shares", "USD", "R" explicitly.

## 10. Design QA checklist

- Does the screen answer its primary question in five seconds?
- Is every number sourced and timestamped?
- Are loading, empty, error, partial, delayed, and permission states designed?
- Does it work at 360 px with no horizontal scroll?
- Can it be completed with a keyboard only?
- Does it pass contrast and focus checks?
- Is anything decorative competing with the data?
- Is anything claiming certainty the data does not support?
- Is there a destructive action without confirmation or undo?
