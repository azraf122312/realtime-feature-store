# Real-Time Feature Store -- common commands.
# Requires: docker compose, uv (https://docs.astral.sh/uv/), Python 3.11+.

COMPOSE := docker compose
PY      := uv run

.DEFAULT_GOAL := help

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ----------------------------------------------------------------- stack lifecycle
.PHONY: up
up: ## Bring up the full local stack
	$(COMPOSE) up -d --build
	@echo "Stack starting. GraphQL: http://localhost:8000/graphql  Flink: http://localhost:8081"

.PHONY: down
down: ## Tear down the stack (keep volumes)
	$(COMPOSE) down

.PHONY: clean
clean: ## Tear down and remove volumes
	$(COMPOSE) down -v

.PHONY: logs
logs: ## Tail logs for all services
	$(COMPOSE) logs -f --tail=100

.PHONY: ps
ps: ## Show running services
	$(COMPOSE) ps

# ----------------------------------------------------------------- pipeline
.PHONY: register-schema
register-schema: ## Register the transaction Avro schema with Schema Registry
	$(PY) python scripts/register_schema.py

.PHONY: submit-flink
submit-flink: ## Submit the Flink SQL feature job
	$(COMPOSE) exec flink-jobmanager ./bin/sql-client.sh -f /opt/flink/sql/feature_pipeline.sql

.PHONY: seed
seed: register-schema ## Seed synthetic transactions into Kafka
	$(PY) python scripts/seed_data.py --rate 1000 --duration 60

.PHONY: feast-apply
feast-apply: ## Apply Feast feature definitions
	cd feast/feature_repo && $(PY) feast apply

# ----------------------------------------------------------------- docs
.PHONY: docs
docs: ## Generate the Obsidian vault from the Feast registry
	$(PY) python obsidian-generator/generate.py --repo feast/feature_repo --out docs/obsidian-vault

# ----------------------------------------------------------------- quality
.PHONY: lint
lint: ## ruff + mypy strict
	$(PY) ruff check .
	$(PY) ruff format --check .
	$(PY) mypy --strict graphql-api/app obsidian-generator airflow/dags scripts

.PHONY: fmt
fmt: ## Auto-format
	$(PY) ruff format .
	$(PY) ruff check --fix .

.PHONY: test
test: ## Unit tests with coverage
	$(PY) pytest --cov --cov-report=term-missing --cov-fail-under=80

.PHONY: contract-test
contract-test: ## Schema registry compatibility + GraphQL schema regression
	$(PY) python scripts/check_schema_compat.py
	$(PY) python graphql-api/tests/check_schema_snapshot.py

.PHONY: load-test
load-test: ## k6 load test against the GraphQL API
	k6 run scripts/load_test.js

# ----------------------------------------------------------------- quality data checks
.PHONY: ge
ge: ## Run Great Expectations suites
	$(PY) great_expectations checkpoint run user_7d_spend

.PHONY: soda
soda: ## Run Soda Core drift checks
	$(PY) soda scan -d feature_store -c soda/configuration.yml soda/checks
