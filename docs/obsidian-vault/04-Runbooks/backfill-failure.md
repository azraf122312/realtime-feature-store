# Runbook: Backfill Failure

**DAG:** `backfill_dag`  |  **Severity:** ticket  |  **Owner:** feature-platform

## Symptoms
- A `backfill_dag` run is marked failed in Airflow.
- `fs backfill` returned a run id but the run did not complete.

## Impact
Historical feature values for the requested window may be missing or partial.
Online values are NOT updated until `materialize_online` succeeds, so serving is
unaffected unless someone re-points online reads at the partial window.

## Diagnosis
1. Open the failed run in Airflow (http://localhost:8080) → identify the failed
   task: `resolve_params`, a mapped `compute_partition`, `materialize_online`, or
   `validate`.
2. `resolve_params` failure → bad `conf` (e.g. `end < start`); fix and re-trigger.
3. `compute_partition` failure → inspect the bounded recompute job logs for the
   specific `dt` partition. Backfill is idempotent — safe to re-run.
4. `validate` failure → Great Expectations/Soda rejected the output. The backfill
   produced bad data; do NOT materialize. Investigate the source for that window.

## Resolution
- Re-trigger the DAG with the same `conf` — partitions are written with overwrite
  semantics, so re-running cannot duplicate data:
  ```bash
  fs backfill user_7d_spend --version v1.0.0 --start <start> --end <end>
  ```
- If only some partitions failed, re-trigger the full range (idempotent) or use the
  Airflow "Clear" action on the failed mapped tasks.

## Prevention
- The DAG retries twice with exponential backoff.
- `validate` is fail-closed, so a bad backfill never reaches the online store.

## Links
- [[03-Pipelines/airflow-backfill]]
- [[01-Features/user_7d_spend.v1.0.0]]
