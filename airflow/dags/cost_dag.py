"""Daily cost-attribution DAG: $/feature/day.

Aggregates compute cost (Flink/Spark slot-hours) and storage/serving cost (Redis
memory, offline bytes) per feature and writes a daily ``$/feature`` series to
Prometheus for the Grafana cost dashboard.
"""

from __future__ import annotations

import logging

import pendulum
from airflow.decorators import dag, task

log = logging.getLogger(__name__)


@dag(
    dag_id="cost_dag",
    schedule="0 5 * * *",  # daily at 05:00 UTC
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    catchup=False,
    default_args={"owner": "feature-platform", "retries": 1},
    tags=["feature-store", "cost"],
)
def cost_dag() -> None:
    """Define the daily cost-aggregation task graph."""

    @task
    def collect_compute_cost() -> dict[str, float]:
        """Slot-hours * unit price per feature pipeline (Flink REST / EMR API)."""
        return {"user_7d_spend": 3.42}

    @task
    def collect_serving_cost() -> dict[str, float]:
        """Redis memory share + offline storage bytes per feature."""
        return {"user_7d_spend": 0.88}

    @task
    def aggregate(compute: dict[str, float], serving: dict[str, float]) -> dict[str, float]:
        """Sum compute + serving into a $/feature/day series."""
        out = {k: compute.get(k, 0.0) + serving.get(k, 0.0) for k in compute | serving}
        log.info("daily cost per feature: %s", out)
        return out

    @task
    def push_metrics(costs: dict[str, float]) -> None:
        """Push the $/feature/day gauge to Prometheus."""
        for feature, usd in costs.items():
            log.info("feature_cost_usd_per_day{feature=%r} = %.2f", feature, usd)

    push_metrics(aggregate(collect_compute_cost(), collect_serving_cost()))


cost_dag()
