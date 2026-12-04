# ADR-0004: Postgres source of truth, immutable analysis versions

Status: proposed.
Date: 2026-12-03.

## Context

The repository stores state in local JSON files. That cannot support multiple
users, concurrency, audit, or reproducibility. Analyses must not be silently
overwritten.

## Decision

Use Postgres for all durable state. Each analysis has immutable versions
containing the fact bundle, sections, evidence, engine version, model, and
prompt version. Renaming and notes mutate metadata only. Regeneration creates a
new version. Deletion is soft for 30 days.

## Consequences

- History and comparison are reliable.
- Storage grows with versions; compress or archive old fact bundles later.
- Every read path must select a version explicitly.
- Migrations and backups become first-class operational work.

## Alternatives considered

- Document store: rejected; relational ownership and billing constraints are
  valuable.
- Mutable analysis rows with an audit log: rejected; harder to reproduce.
