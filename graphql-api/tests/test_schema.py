"""End-to-end GraphQL execution tests against the in-memory stores."""

from __future__ import annotations

import pytest

from app.context import GraphQLContext
from app.schema import schema


@pytest.mark.asyncio
async def test_feature_discovery(context: GraphQLContext) -> None:
    """features() returns the registered user_7d_spend feature with metadata."""
    result = await schema.execute(
        """
        query {
          features(filter: { domain: "fraud" }) {
            totalCount
            edges { node { name version owner status } }
          }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    data = result.data["features"]
    assert data["totalCount"] == 1
    node = data["edges"][0]["node"]
    assert node["name"] == "user_7d_spend"
    assert node["version"] == "v1.0.0"
    assert node["status"] == "production"


@pytest.mark.asyncio
async def test_feature_schema_and_lineage(context: GraphQLContext) -> None:
    """A single feature exposes its field schema and lineage."""
    result = await schema.execute(
        """
        query {
          feature(name: "user_7d_spend") {
            schema { name type }
            lineage { pipeline upstream downstream }
          }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    feat = result.data["feature"]
    field_names = {f["name"] for f in feat["schema"]}
    assert {"spend_7d", "txn_count_7d"} <= field_names
    assert feat["lineage"]["pipeline"].endswith("feature_pipeline.sql")


@pytest.mark.asyncio
async def test_point_in_time_masks_future_values(context: GraphQLContext) -> None:
    """asOf earlier than the value's event_timestamp masks the value (no leakage)."""
    result = await schema.execute(
        """
        query {
          featureVector(
            entityRows: [{ entity: "user", key: "user_42" }]
            features: ["user_7d_spend:spend_7d"]
            asOf: "2026-04-01T00:00:00Z"
          ) { entityKey values eventTimestamp }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    vec = result.data["featureVector"][0]
    assert vec["values"]["user_7d_spend:spend_7d"] is None
    assert vec["eventTimestamp"] is None


@pytest.mark.asyncio
async def test_point_in_time_returns_past_values(context: GraphQLContext) -> None:
    """asOf after the value's event_timestamp returns the value."""
    result = await schema.execute(
        """
        query {
          featureVector(
            entityRows: [{ entity: "user", key: "user_42" }]
            features: ["user_7d_spend:spend_7d"]
            asOf: "2026-06-01T00:00:00Z"
          ) { values }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    assert result.data["featureVector"][0]["values"]["user_7d_spend:spend_7d"] == 1234.5


@pytest.mark.asyncio
async def test_drift_report_flags_shift(context: GraphQLContext) -> None:
    """A clearly shifted current sample is classified as drift."""
    result = await schema.execute(
        """
        query {
          driftReport(feature: "user_7d_spend", window: "P7D") {
            psi status
          }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    report = result.data["driftReport"]
    assert report["status"] in {"warn", "drift"}


@pytest.mark.asyncio
async def test_trigger_backfill_mutation(context: GraphQLContext) -> None:
    """The backfill mutation returns a queued job with a run id."""
    result = await schema.execute(
        """
        mutation {
          triggerBackfill(
            feature: "user_7d_spend", version: "v1.0.0",
            start: "2026-01-01T00:00:00Z", end: "2026-01-07T00:00:00Z"
          ) { feature status dagRunId }
        }
        """,
        context_value=context,
    )
    assert result.errors is None
    job = result.data["triggerBackfill"]
    assert job["status"] == "queued"
    assert job["dagRunId"].startswith("backfill__user_7d_spend")
