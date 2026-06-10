# ADR-005: PSI + KS test for drift detection, Soda + Great Expectations for quality

- **Status:** Accepted
- **Date:** 2026-01-18
- **Deciders:** Feature Platform & Fraud teams

## Context

Silent feature drift degrades downstream models. We need both hard data contracts
(ranges, nullability, row counts) and statistical drift detection on distributions.

## Decision

- **Contracts:** Great Expectations suites per feature/version (ranges, quantiles,
  nullability, row counts) — fail-closed in the quality DAG and on backfill.
- **Drift:** Soda Core checks plus an in-house metric pair — **PSI** (alert at
  > 0.2, warn at > 0.1) and a **two-sample KS test** (alert at p < 0.01). Exposed
  via the GraphQL `driftReport` query and the `fs drift` CLI.

## Consequences

- **+** Two complementary signals: PSI for binned magnitude, KS for shape.
- **+** Drift surfaced in the API/CLI, not just dashboards — consumable in pipelines
  (the `fs drift` command exits non-zero on drift, so jobs can gate on it).
- **+** Thresholds are config, tunable per feature criticality.
- **−** PSI bucketing is sensitive to reference window choice; documented in the
  drift runbook.
- **−** Approximate KS p-value in the API path; the Airflow DAG uses scipy for the
  authoritative value.

## Alternatives considered

- **Evidently** — rich reports, but heavier and overlaps with our API surface.
- **Only Great Expectations** — catches contract violations, not gradual drift.
