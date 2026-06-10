# ADR-001: Use Feast as the feature store framework

- **Status:** Accepted
- **Date:** 2026-01-10
- **Deciders:** Feature Platform team

## Context

We need point-in-time-correct historical retrieval, an online/offline split, and a
registry that multiple consumers (API, CLI, Airflow, docs) can read. Building this
from scratch is a multi-quarter effort and a well-trodden problem.

## Decision

Adopt **Feast** with a Redis online store and a PostgreSQL SQL registry. Offline
storage is file-based Parquet locally and Iceberg/Glue in production.

## Consequences

- **+** Point-in-time joins, materialization, and TTL handling are provided.
- **+** Single source of truth for feature metadata across all consumers.
- **+** Large community, pluggable stores (Redis/DynamoDB, Parquet/BigQuery).
- **−** Feast's registry is metadata-only; serving freshness still depends on our
  Flink → Redis materializer. We own that glue (`scripts/online_materializer.py`).
- **−** Some opinionated abstractions; custom features (drift API) live alongside,
  not inside, Feast.

## Alternatives considered

- **Tecton** — managed, excellent, but proprietary and not portfolio-reproducible.
- **Hand-rolled Redis + Parquet** — full control, but we'd reimplement point-in-time
  correctness and registry semantics (high risk, low differentiation).
