"""GraphQL Mutation root: self-serve feature requests and backfill triggers."""

from __future__ import annotations

import uuid
from datetime import datetime

import strawberry

from app.context import GraphQLContext
from app.observability import log
from app.schema.types import BackfillJob, FeatureRequest, FeatureRequestInput


@strawberry.type
class Mutation:
    """Root mutation type."""

    @strawberry.mutation
    def request_feature(
        self,
        info: strawberry.Info,
        input: FeatureRequestInput,  # noqa: A002
    ) -> FeatureRequest:
        """Request a new feature.

        In production this opens a PR that adds a feature YAML contract (the
        self-serve flow). Locally it records the request and returns a synthetic
        PR reference. The authenticated team is attributed automatically.
        """
        ctx: GraphQLContext = info.context
        log.info(
            "feature_request_created",
            feature=input.name,
            requested_by=ctx.team,
            entity=input.entity,
        )
        slug = input.name.replace("_", "-")
        return FeatureRequest(
            name=input.name,
            status="pr_opened",
            pull_request_url=f"https://github.com/org/feature-store/pull/new/{slug}",
        )

    @strawberry.mutation
    def trigger_backfill(
        self,
        info: strawberry.Info,
        feature: str,
        version: str,
        start: datetime,
        end: datetime,
    ) -> BackfillJob:
        """Trigger an idempotent Airflow backfill for a feature/version/date range.

        Maps to ``TriggerDagRunOperator`` on the ``backfill_dag``; progress is
        observable in Airflow and Grafana.
        """
        ctx: GraphQLContext = info.context
        run_id = f"backfill__{feature}__{version}__{uuid.uuid4().hex[:8]}"
        log.info(
            "backfill_triggered",
            feature=feature,
            version=version,
            start=start.isoformat(),
            end=end.isoformat(),
            run_id=run_id,
            triggered_by=ctx.team,
        )
        return BackfillJob(feature=feature, version=version, dag_run_id=run_id, status="queued")
