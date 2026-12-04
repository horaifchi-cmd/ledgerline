# ADR-0002: Deterministic calculations, AI narration only

Status: proposed.
Date: 2026-12-03.

## Context

The product's trust depends on numbers being correct and reproducible. Language
models are useful for explanation but unreliable for arithmetic and prone to
inventing specifics.

## Decision

All market data, indicators, structure, levels, sizing, and risk are computed in
`packages/analytics`. The model receives a frozen, versioned fact bundle and may
only narrate it. Every numeric token in prose is validated against the bundle;
violations trigger a repair attempt and then a partial report with the narrative
marked unavailable.

The model never:
- computes or adjusts a price, indicator, or position size,
- introduces a ticker, date, or statistic not in the bundle,
- claims a calculation it did not perform.

## Consequences

- Reports are reproducible by fact-bundle hash and engine version.
- The product still works when the model is down.
- More engineering in the fact bundle and validators, less prompt tuning.
- Some narrative flexibility is lost; that is acceptable for trust.

## Alternatives considered

- Model computes indicators from raw data: rejected, unverifiable.
- Model writes free text with a disclaimer: rejected, does not prevent
  fabrication.
