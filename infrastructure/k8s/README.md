# Kubernetes deployment

Production deployment uses Helm. The local `docker-compose.yml` is the
development equivalent; this directory holds the cloud-native manifests.

## Components

| Component | Chart / Operator | Notes |
|-----------|------------------|-------|
| Flink | `flink-kubernetes-operator` | HA JobManager, RocksDB state, S3 checkpoints |
| GraphQL API | `graphql-api/` (this repo) | HPA on QPS + p99 latency |
| Airflow | `apache-airflow` chart | KubernetesExecutor, Git-sync DAGs |
| Prometheus/Grafana | `kube-prometheus-stack` | Scrapes Flink + API + pushgateway |
| Redis / Postgres | managed (ElastiCache / RDS) | see `../terraform` |

## Deploy

```bash
helm repo add flink-operator https://downloads.apache.org/flink/flink-kubernetes-operator-1.8.0/
helm install flink-operator flink-operator/flink-kubernetes-operator -n feature-store --create-namespace
kubectl apply -f flink-deployment.yaml
helm install graphql-api ./charts/graphql-api -n feature-store -f values-prod.yaml
```

## SLOs enforced by manifests

- GraphQL API: HPA targets p99 < 100ms; PodDisruptionBudget keeps 99.9% availability.
- Flink: HA mode with 2+ JobManagers; checkpoint interval 10s for < 2min recovery.
- Network policies restrict online-store access to the API and materializer only.

> The Flink `FlinkDeployment` CR and Helm charts are scaffolded here; populate
> image tags and S3 bucket names per environment before applying.
