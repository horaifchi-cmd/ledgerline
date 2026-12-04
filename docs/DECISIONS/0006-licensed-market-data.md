# ADR-0006: Licensed market data only in production

Status: proposed.
Date: 2026-12-03.

## Context

The repository uses Yahoo Finance chart JSON and RSS plus Stooq, all unofficial
or unlicensed for commercial display. Shipping them in a paid product creates
contract, reliability, and legal risk.

## Decision

Production uses a contracted provider with written commercial display rights,
documented rate limits, and acceptable history depth. The provider sits behind
an adapter. Yahoo and Stooq are allowed only in local fixtures or clearly
labeled prototype environments, never in a paid flow.

## Consequences

- A real data budget and procurement step.
- Provider-specific normalization and caching rules.
- Ability to swap providers without touching the analytics core.
- No production dependency on scraped or undocumented endpoints.
