# ADR-0007: MVP scope is US-listed stocks and ETFs

Status: proposed.
Date: 2026-12-03.

## Context

The repository's data and calculations are US-equity-centric: 13F US-listed
holdings, SEC XBRL, US tax lots, House disclosures. Adding forex, metals,
indices, or crypto multiplies session calendars, contract specifications,
pip/tick math, and data licensing.

## Decision

The MVP supports US-listed stocks and ETFs only. Other asset classes are
explicitly out of scope until the equities workflow retains users.

## Consequences

- Simpler instrument metadata and risk math.
- The NYSE calendar is sufficient for session status.
- The marketing must not imply broader coverage.
- Expansion requires new contract specs and provider coverage, planned as a
  separate milestone.
