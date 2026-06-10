# ADR-006: A dependency-light CLI as the primary data-scientist interface

- **Status:** Accepted
- **Date:** 2026-01-20
- **Deciders:** Feature Platform & DS teams

## Context

Data scientists want to discover and consume features from notebooks and terminals
without learning GraphQL or wiring infrastructure. The GraphQL API is the right
machine interface; it is not the right human interface for quick discovery.

## Decision

Ship **`fs`**, a stdlib-only CLI (`cli/fs`) that wraps the GraphQL API:
`fs features list/get`, `fs serve` (point-in-time), `fs drift`, `fs backfill`.
Zero third-party dependencies so it installs instantly anywhere Python runs. Auth
via `FS_API_KEY`; endpoint via `FS_ENDPOINT`.

## Consequences

- **+** Lowest-friction adoption path for the primary user persona.
- **+** `fs drift` exits non-zero on drift, so it composes into pipelines/CI.
- **+** No dependency footprint to conflict with notebook environments.
- **−** Hand-rolled argparse UX vs. a richer framework (Typer/Click).
- **−** Output formatting is basic tables; rich rendering deferred.

## Alternatives considered

- **Python SDK only** — more powerful, but higher friction for quick CLI use.
- **Typer-based CLI** — nicer UX, but adds a dependency tree we deliberately avoid
  for a tool meant to drop into any environment.
