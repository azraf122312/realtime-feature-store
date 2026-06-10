# ADR-003: GraphQL (Strawberry + FastAPI) for the serving/discovery API

- **Status:** Accepted
- **Date:** 2026-01-14
- **Deciders:** Feature Platform team

## Context

Consumers need flexible discovery (filter by domain/tier/owner), nested traversal
(entity → features → lineage), and serving in one round trip. REST would force
many endpoints or over-fetching.

## Decision

Expose a **GraphQL** API using **Strawberry** (code-first, type-hint-native) on
**FastAPI**. DataLoaders prevent N+1; the SDL is snapshot-tested for regressions.

## Consequences

- **+** One query graph for discovery + serving + monitoring.
- **+** Code-first schema stays in lockstep with Python types (mypy strict).
- **+** Schema snapshot test makes breaking API changes explicit in review.
- **−** Caching/rate-limiting is more bespoke than REST; handled in middleware.
- **−** Clients must learn GraphQL — mitigated by the `fs` CLI for data scientists.

## Alternatives considered

- **REST + OpenAPI** — simpler caching, but rigid for nested discovery.
- **gRPC** — great for serving latency, poor for ad-hoc discovery and browsers.
