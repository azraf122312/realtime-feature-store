#!/usr/bin/env bash
# One-command local bring-up: stack -> schema -> Flink job -> seed.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> Bringing up the stack"
docker compose up -d --build

echo "==> Waiting for Schema Registry"
until curl -fsS http://localhost:8085/subjects >/dev/null 2>&1; do sleep 3; done

echo "==> Registering Avro schema"
uv run python scripts/register_schema.py

echo "==> Waiting for Flink JobManager"
until curl -fsS http://localhost:8081/overview >/dev/null 2>&1; do sleep 3; done

echo "==> Submitting Flink feature job"
docker compose exec -T flink-jobmanager ./bin/sql-client.sh -f /opt/flink/sql/feature_pipeline.sql || \
  echo "   (submit via 'make submit-flink' if the SQL client needs a TTY)"

echo "==> Seeding synthetic transactions (60s @ 1k eps)"
uv run python scripts/seed_data.py --rate 1000 --duration 60

cat <<EOF

Local stack is up:
  GraphQL    http://localhost:8000/graphql
  Flink UI   http://localhost:8081
  Airflow    http://localhost:8080  (admin/admin)
  Grafana    http://localhost:3000  (admin/admin)
  Jaeger     http://localhost:16686

Try:  fs features list   |   fs serve user_7d_spend --entity user --key user_42
EOF
