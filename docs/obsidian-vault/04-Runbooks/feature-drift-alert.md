# Runbook: Feature Drift Alert (PSI > 0.2 / KS p < 0.01)

**Alert:** `FeatureDriftDetected`  |  **Severity:** page  |  **Owner:** fraud-team

## Symptoms
- PagerDuty fires `FeatureDriftDetected` for a feature.
- Grafana "Distribution drift — PSI" panel is red.
- `fs drift <feature>` exits non-zero.

## Impact
Downstream models may be scoring on a shifted distribution → degraded precision/recall.
Tier-1 features (e.g. `user_7d_spend`) feed real-time fraud decisions.

## Diagnosis
1. Confirm the drift is real, not a pipeline artifact:
   ```bash
   fs drift user_7d_spend --window P7D
   fs features get user_7d_spend            # check owner, lineage
   ```
2. Check upstream volume/late-data: Flink UI (http://localhost:8081) → watermarks,
   backpressure. A stalled source can masquerade as drift.
3. Check the DLQ rate (schema violations dropping good data):
   Grafana → "Schema-violation DLQ rate".
4. Inspect the reference vs current window in the quality DAG logs (`quality_dag`).

## Resolution
- **Genuine population shift (e.g. seasonal):** update the reference window and
  re-baseline the GE quantile expectations; notify model owners to consider retrain.
- **Upstream data issue:** fix the producer/schema; replay DLQ once corrected.
- **Pipeline bug:** roll back the offending Flink SQL version; backfill the window:
  ```bash
  fs backfill user_7d_spend --version v1.0.0 --start <start> --end <end>
  ```

## Postmortem
Use the template in `06-Incidents/`. Capture: detection latency, root cause,
whether models were affected, and the reference-window decision.

## Links
- [[01-Features/user_7d_spend.v1.0.0]]
- [[05-ADRs/005-drift-detection]]
- [[03-Pipelines/flink-transactions]]
