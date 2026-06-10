# Real-Time Feature Store

A production-grade, real-time feature store demonstrating point-in-time correctness,
feature versioning, drift detection, self-serve discovery, and operational excellence.

> **Status:** Reference implementation. The local stack runs end-to-end via Docker
> Compose. Cloud (Terraform/K8s) manifests are provided as deployable starting points.

---

## Architecture

```mermaid
flowchart LR
    subgraph Ingest["Ingestion (Event Time)"]
        SRC[Synthetic / Prod Events] -->|Avro| K[(Kafka)]
        SR[Schema Registry] -.contract.-> K
        K --> F[Flink SQL Job<br/>watermarks, dedup,<br/>7d rolling window]
        F -->|schema violation| DLQ[(Dead Letter Queue)]
    end

    subgraph Store["Feature Store (Feast)"]
        F -->|exactly-once| OFF[(Offline Store<br/>Parquet / Iceberg)]
        F -->|TTL writes| ON[(Online Store<br/>Redis)]
        REG[(Registry<br/>PostgreSQL)]
    end

    subgraph Serve["Self-Serve Layer"]
        API[GraphQL API<br/>Strawberry + FastAPI]
        ON --> API
        OFF --> API
        REG --> API
    end

    subgraph Ops["Operational Excellence"]
        AF[Airflow<br/>backfill / quality / cost]
        GE[Great Expectations]
        SODA[Soda Core<br/>drift / PSI / KS]
        OBS[Obsidian Vault<br/>auto-generated docs]
        GRAF[Grafana / Prometheus / Jaeger]
    end

    OFF --> AF
    AF --> GE
    AF --> SODA
    SODA -->|PSI > 0.2| GRAF
    REG --> OBS
    API --> GRAF
    DLQ --> SODA
```

## Component map

| Layer | Tech | Path |
|-------|------|------|
| Stream processing | Apache Flink (SQL) | `flink/` |
| Feature serving | Feast (Redis + Postgres) | `feast/` |
| Schema registry | Confluent Schema Registry (Avro) | `flink/sql/`, `scripts/` |
| Orchestration | Airflow (dynamic DAGs) | `airflow/dags/` |
| API | GraphQL (Strawberry + FastAPI) | `graphql-api/` |
| **CLI for data scientists** | stdlib `fs` (wraps GraphQL) | `cli/` |
| Observability | OTel → Prometheus → Grafana | `monitoring/` |
| Quality | Great Expectations + Soda Core | `great_expectations/`, `soda/` |
| Docs | Obsidian Vault (generated) | `obsidian-generator/`, `docs/obsidian-vault/` |
| CI/CD | GitHub Actions | `.github/workflows/` |
| Infra | Docker Compose + Terraform | `docker-compose.yml`, `infrastructure/` |

## Quickstart

```bash
# 1. Bring up the full local stack
make up

# 2. Seed synthetic transactions (drives the Flink job)
make seed

# 3. Open the GraphQL playground
open http://localhost:8000/graphql

# 4. Generate the Obsidian docs vault from the Feast registry
make docs

# 5. Tear down
make down
```

### Service endpoints (local)

| Service | URL |
|---------|-----|
| GraphQL API + Playground | http://localhost:8000/graphql |
| Flink Web UI | http://localhost:8081 |
| Airflow | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Jaeger | http://localhost:16686 |
| Schema Registry | http://localhost:8085 |

## Example GraphQL queries

Discovery:
```graphql
query {
  features(filter: { domain: "fraud", tier: "tier1" }) {
    edges { node { name version owner ttl tags } }
  }
}
```

Point-in-time serving:
```graphql
query {
  featureVector(
    entityRows: [{ entity: "user", key: "user_42" }]
    features: ["user_7d_spend:spend_7d"]
    asOf: "2026-06-01T00:00:00Z"
  ) {
    entityKey
    values
    eventTimestamp
  }
}
```

Drift report:
```graphql
query {
  driftReport(feature: "user_7d_spend", window: "P7D") {
    psi
    ksPValue
    status
  }
}
```

## `fs` — CLI for data scientists

The primary human interface. Discover and consume features without learning
GraphQL or touching infrastructure (see [ADR-006](adrs/006-cli-for-data-scientists.md)).

```bash
uv pip install -e ./cli
export FS_ENDPOINT=http://localhost:8000/graphql FS_API_KEY=local-dev-key

fs features list --domain fraud --tier tier1     # discover
fs features get user_7d_spend                    # inspect schema + lineage
fs serve user_7d_spend --entity user --key user_42 --as-of 2026-06-01T00:00:00Z
fs drift user_7d_spend --window P7D              # exits non-zero on drift
fs backfill user_7d_spend --version v1.0.0 --start 2026-01-01 --end 2026-01-07
```

Zero third-party dependencies, so it drops into any notebook or CI environment.
Full reference: [`cli/README.md`](cli/README.md).

## Documentation

- Architecture Decision Records: [`adrs/`](adrs/)
- Runbooks: [`monitoring/runbooks/`](monitoring/runbooks/)
- Generated knowledge vault: [`docs/obsidian-vault/`](docs/obsidian-vault/)

## Repository layout

See the [CLAUDE.md](CLAUDE.md) spec for the full target structure and acceptance
criteria. Key directories are wired and runnable; see each subdirectory README for
component-specific details.

## Development

```bash
uv sync                 # install all workspace deps
make lint               # ruff + mypy strict
make test               # pytest with coverage
make contract-test      # schema registry + GraphQL schema regression
```
