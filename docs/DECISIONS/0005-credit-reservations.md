# ADR-0005: Reserve, commit, or release credits

Status: proposed.
Date: 2026-12-03.

## Context

Analysis jobs are expensive and can fail. Charging at request time
double-charges failures; charging only at the end allows abuse and overspend.

## Decision

Use an append-only usage ledger with a reservation per job:

1. On request, validate entitlement and insert a reservation with a unique
   idempotency key.
2. On success, commit the reservation to the ledger.
3. On failure, release it.
4. Expired reservations are reconciled by a scheduled job.

Balances are derived from the ledger, never edited in place.

## Consequences

- Concurrent requests cannot overspend.
- Retries with the same key are safe.
- A reconciliation job is required.
- The UI must show reserved and available credits distinctly.
