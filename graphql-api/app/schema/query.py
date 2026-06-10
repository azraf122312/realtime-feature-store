"""GraphQL Query root: discovery, point-in-time serving, and monitoring."""

from __future__ import annotations

from datetime import datetime
from typing import cast

import strawberry
from strawberry.scalars import JSON

from app.context import GraphQLContext
from app.schema.types import (
    DriftReport,
    Entity,
    EntityRowInput,
    Feature,
    FeatureConnection,
    FeatureEdge,
    FeatureFilter,
    FeatureHealth,
    FeatureVector,
)


@strawberry.type
class Query:
    """Root query type."""

    @strawberry.field
    def features(
        self,
        info: strawberry.Info,
        filter: FeatureFilter | None = None,  # noqa: A002 - GraphQL arg name
        first: int = 50,
        offset: int = 0,
    ) -> FeatureConnection:
        """Discover features with optional filtering and pagination."""
        ctx: GraphQLContext = info.context
        f = filter or FeatureFilter()
        defs = ctx.stores.registry.features(domain=f.domain, tier=f.tier, owner=f.owner)
        page = defs[offset : offset + first]
        edges = [FeatureEdge(node=Feature.from_def(d)) for d in page]
        return FeatureConnection(edges=edges, total_count=len(defs))

    @strawberry.field
    def feature(
        self, info: strawberry.Info, name: str, version: str | None = None
    ) -> Feature | None:
        """Fetch a single feature by name (latest version by default)."""
        ctx: GraphQLContext = info.context
        d = ctx.stores.registry.feature(name, version)
        return Feature.from_def(d) if d else None

    @strawberry.field
    def entities(self, info: strawberry.Info) -> list[Entity]:
        """List all entities."""
        ctx: GraphQLContext = info.context
        return [
            Entity(name=e.name, join_keys=e.join_keys, description=e.description)
            for e in ctx.stores.registry.entities()
        ]

    @strawberry.field
    async def feature_vector(
        self,
        info: strawberry.Info,
        entity_rows: list[EntityRowInput],
        features: list[str],
        as_of: datetime | None = None,
    ) -> list[FeatureVector]:
        """Point-in-time correct feature serving.

        ``features`` are ``"<view>:<field>"`` strings. When ``as_of`` is given,
        values are masked if their event timestamp is in the future relative to
        ``as_of`` (no leakage).
        """
        ctx: GraphQLContext = info.context
        # Group requested fields by feature view.
        by_view: dict[str, list[str]] = {}
        for spec in features:
            view, _, field_name = spec.partition(":")
            by_view.setdefault(view, []).append(field_name or "spend_7d")

        out: list[FeatureVector] = []
        for row in entity_rows:
            merged: dict[str, float | int | str | None] = {}
            latest_ts: datetime | None = None
            for view, fields in by_view.items():
                if as_of is not None:
                    fv = await ctx.stores.serving.point_in_time_vector(view, row.key, fields, as_of)
                else:
                    fv = await ctx.stores.serving.online_vector(view, row.key, fields)
                merged.update({f"{view}:{k}": v for k, v in fv.values.items()})
                if fv.event_timestamp:
                    latest_ts = (
                        fv.event_timestamp
                        if latest_ts is None
                        else max(latest_ts, fv.event_timestamp)
                    )
            out.append(
                FeatureVector(
                    entity_key=row.key, values=cast(JSON, merged), event_timestamp=latest_ts
                )
            )
        return out

    @strawberry.field
    def feature_health(self, info: strawberry.Info, name: str) -> FeatureHealth:
        """Operational health for a feature."""
        ctx: GraphQLContext = info.context
        h = ctx.stores.monitoring.feature_health(name)
        return FeatureHealth(
            feature=h.feature,
            freshness_seconds=h.freshness_seconds,
            online_row_count=h.online_row_count,
            null_rate=h.null_rate,
            status=h.status,
        )

    @strawberry.field
    def drift_report(self, info: strawberry.Info, feature: str, window: str) -> DriftReport:
        """Distribution drift report over an ISO-8601 duration window (e.g. ``P7D``)."""
        ctx: GraphQLContext = info.context
        r = ctx.stores.monitoring.drift_report(feature, window)
        return DriftReport(
            feature=r.feature,
            window=r.window,
            psi=r.psi,
            ks_p_value=r.ks_p_value,
            status=r.status,
            computed_at=r.computed_at,
        )
