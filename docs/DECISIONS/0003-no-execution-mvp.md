# ADR-0003: No broker execution in the MVP

Status: proposed.
Date: 2026-12-03.

## Context

The source repository can draft a ticket and ask for an explicit yes, but it
never talks to a broker. A SaaS that places orders inherits broker
authorization, order-state reconciliation, partial fills, regulatory exposure,
and a much larger security surface.

## Decision

The MVP has no broker connection and no order placement. It provides analysis,
a risk calculator, and saved research. Any future execution is a separate
project with its own threat model, compliance review, and release gate.

## Consequences

- Smaller regulatory and security scope.
- Users act in their own broker; the product is decision support.
- The risk calculator must be good enough to stand alone.
- No "one-click trade" growth loop; retention must come from research value.

## Alternatives considered

- Paper trading only: tempting, but still requires a broker integration and
  order-state model; defer until the research loop is proven.
- Live execution via a brokerage MCP connector: rejected; the host-agent
  boundary is not a security control.
