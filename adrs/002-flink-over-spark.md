# ADR-002: Apache Flink over Spark Structured Streaming for ingestion

- **Status:** Accepted
- **Date:** 2026-01-12
- **Deciders:** Feature Platform team

## Context

Features must be event-time-correct with sub-5-minute end-to-end latency, true
exactly-once semantics, and per-event windowed aggregation (7-day rolling sum).

## Decision

Use **Apache Flink (SQL API)** as the stream processor.

## Consequences

- **+** Native event-time + watermarks; correct late-data handling out of the box.
- **+** True exactly-once via checkpointing and the two-phase-commit Kafka sink.
- **+** Per-event emission with `OVER` windows — no micro-batch latency floor.
- **+** SQL API keeps feature logic declarative and version-controlled.
- **−** Operationally heavier than a library (JobManager/TaskManager topology).
- **−** Smaller talent pool than Spark; mitigated by SQL-first authoring.

## Alternatives considered

- **Spark Structured Streaming** — micro-batch adds latency; exactly-once to
  arbitrary sinks is harder; event-time semantics less ergonomic.
- **Kafka Streams** — great for JVM apps, but no SQL-first authoring and weaker
  windowing ergonomics for analytics-style features.
