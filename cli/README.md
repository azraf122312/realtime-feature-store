# `fs` — Feature Store CLI

Zero-dependency CLI for data scientists to discover and consume features.

## Install

```bash
uv pip install -e ./cli      # or: pip install -e ./cli
export FS_ENDPOINT=http://localhost:8000/graphql
export FS_API_KEY=local-dev-key
```

## Commands

```bash
fs features list --domain fraud --tier tier1   # discover
fs features get user_7d_spend                  # inspect (schema, lineage, owner)
fs features get user_7d_spend --json           # machine-readable

# Serve a point-in-time-correct feature vector
fs serve user_7d_spend --entity user --key user_42 --as-of 2026-06-01T00:00:00Z

# Drift — exits non-zero when drift is detected (composes into pipelines/CI)
fs drift user_7d_spend --window P7D

# Trigger an idempotent backfill
fs backfill user_7d_spend --version v1.0.0 --start 2026-01-01 --end 2026-01-07
```

## Why a CLI?

See [ADR-006](../adrs/006-cli-for-data-scientists.md). The GraphQL API is the
machine interface; `fs` is the human interface for the primary user persona. It
ships with no third-party dependencies so it drops into any notebook or CI
environment without conflicts.
