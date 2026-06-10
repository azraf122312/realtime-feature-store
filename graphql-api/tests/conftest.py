"""Shared pytest fixtures for the GraphQL API."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make the app package importable and point the registry at the repo's features.
_API_ROOT = Path(__file__).resolve().parents[1]
_PROJECT_ROOT = _API_ROOT.parent
sys.path.insert(0, str(_API_ROOT))

from app.context import AppStores, GraphQLContext  # noqa: E402
from app.store.monitoring import FeatureHealth, MonitoringStore  # noqa: E402
from app.store.registry import Registry  # noqa: E402
from app.store.serving import ServingStore  # noqa: E402


@pytest.fixture
def stores() -> AppStores:
    """In-memory stores seeded for deterministic tests."""
    registry = Registry.from_repo(_PROJECT_ROOT / "feast" / "feature_repo")
    serving = ServingStore(
        seed={
            "user_7d_spend:user_42": {
                "spend_7d": 1234.5,
                "txn_count_7d": 7,
                "event_timestamp": "2026-05-01T00:00:00+00:00",
            }
        }
    )
    monitoring = MonitoringStore(
        samples={"user_7d_spend": ([1.0, 2.0, 3.0, 4.0, 5.0], [1.1, 2.2, 9.0, 12.0, 30.0])},
        health={
            "user_7d_spend": FeatureHealth(
                feature="user_7d_spend",
                freshness_seconds=42.0,
                online_row_count=1000,
                null_rate=0.0,
                status="healthy",
            )
        },
    )
    return AppStores(registry=registry, serving=serving, monitoring=monitoring)


@pytest.fixture
def context(stores: AppStores) -> GraphQLContext:
    """A GraphQL context authenticated as the fraud team."""
    return GraphQLContext(stores=stores, team="fraud-team")
