# Runbook: Online Store (Redis) OOM / High Latency

**Alert:** `ServingLatencyHigh`  |  **Severity:** page  |  **Owner:** feature-platform

## Symptoms
- GraphQL p99 latency > 100ms (Grafana "Serving latency" panel red).
- Redis `used_memory` near `maxmemory`; evictions climbing.
- `featureVector` queries return nulls for keys that should exist (evicted).

## Impact
Feature serving degraded or returning stale/missing values → real-time decisions
fall back to defaults.

## Diagnosis
1. Redis memory + evictions:
   ```bash
   docker compose exec redis redis-cli info memory | grep -E 'used_memory_human|maxmemory_human'
   docker compose exec redis redis-cli info stats | grep evicted_keys
   ```
2. Confirm TTLs are being set (materializer healthy):
   ```bash
   docker compose exec redis redis-cli --scan --pattern 'feast:*' | head
   docker compose exec redis redis-cli ttl feast:user_7d_spend:user_42
   ```
3. Check the materializer is keeping up (no consumer lag on `online.*`).

## Resolution
- **Eviction storm:** raise `maxmemory` (compose / ElastiCache node size) or reduce
  TTL buffer if over-provisioned. Policy is `volatile-ttl` — only TTL'd keys evict.
- **Missing TTLs (memory grows unbounded):** restart/redeploy
  `scripts/online_materializer.py`; verify `--ttl-days` matches feature TTL + 1.
- **Hot-key latency:** add a read-through cache or replica; shard by entity prefix.

## Prevention
- Capacity alert at 80% `maxmemory`.
- TTL = feature TTL + 1 day buffer (enforced by the materializer and ADR-001).

## Links
- [[03-Pipelines/flink-transactions]]
- [[05-ADRs/001-use-feast]]
