# ADR-0008: Custom SVG candlestick chart

Status: accepted.
Date: 2026-12-03.

## Context

M3 needs candlesticks, a volume pane, SMA overlays, evidence levels, a
crosshair, visible-range pan/zoom, and an accessible table. Adding a charting
package brings another client bundle, a license review, and an API that may not
match this Next.js and React version. The stored series is capped at 500 bars
per request and the workspace renders a 30-120 bar window.

## Decision

Draw the chart with a small, repository-owned SVG component. Keep viewport math
as pure module functions with their own tests. Pair the chart with a table that
lists every bar in the current window so values are available without pointer
use. Do not add a charting dependency for the fixture build.

## Consequences

- No third-party chart license or package, and no client-side data source.
- The SVG is server-rendered and client-hydrated; controls are native buttons.
- The component must stay small. A 5,000-bar performance and accessibility test
  is required before a much larger window becomes a product requirement.
- If interaction targets fail later, ADR-0008 can be superseded by a licensed
  charting library review; no current behavior depends on that outcome.
