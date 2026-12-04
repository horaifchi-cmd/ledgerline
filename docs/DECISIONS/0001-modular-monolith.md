# ADR-0001: Modular monolith with Next.js and FastAPI

Status: proposed.
Date: 2026-12-03.

## Context

The MVP has one product surface, a small team, and an analytics core written in
Python. Microservices, event buses, and a separate data platform would add
deployment and consistency costs before there is scale or team structure.

## Decision

Ship one web app (Next.js) and one API deployable (FastAPI) with a shared
Postgres database and a Redis-backed worker. Keep domain modules inside the API
with explicit service boundaries. Extract a service only when a measured
constraint (independent scaling, team ownership, failure isolation) requires it.

## Consequences

- One deploy, one migration path, simpler local development.
- Module boundaries must be enforced by review and import rules, not network
  boundaries.
- The analytics package stays framework-free so it can move to a worker or a
  separate service later.
- Scaling is vertical first, then worker replication, then read replicas.

## Alternatives considered

- Microservices from day one: rejected as premature complexity.
- Serverless functions per endpoint: rejected for cold starts and shared
  analytics state.
- All-in-one Next.js API routes: rejected because the analytics port is Python.
