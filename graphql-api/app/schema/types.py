"""GraphQL type definitions (Strawberry), mapped from store domain models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, cast

import strawberry
from strawberry.scalars import JSON

from app.store.models import FeatureDef

if TYPE_CHECKING:
    from app.context import GraphQLContext


@strawberry.type
class Field:
    """A field in a feature schema."""

    name: str
    type: str
    description: str = ""


@strawberry.type
class Lineage:
    """Upstream/downstream lineage."""

    upstream: list[str]
    pipeline: str | None
    downstream: list[str]


@strawberry.type
class QualityMetrics:
    """Latest quality snapshot for a feature."""

    psi: float
    ks_p_value: float
    null_rate: float
    status: str


@strawberry.type
class Feature:
    """A versioned feature with discovery, lineage, and quality metadata."""

    name: str
    version: str
    entity_name: str
    description: str | None
    owner: str | None
    ttl: str | None
    status: str

    @strawberry.field
    def tags(self) -> JSON:
        """Arbitrary string tags as a JSON object."""
        return cast(JSON, self._def.tags)

    @strawberry.field
    def schema(self) -> list[Field]:
        """The feature's field schema."""
        return [
            Field(name=f.name, type=f.type, description=f.description)
            for f in self._def.schema_fields
        ]

    @strawberry.field
    def lineage(self) -> Lineage | None:
        """Data lineage for the feature."""
        lin = self._def.lineage
        if lin is None:
            return None
        return Lineage(upstream=lin.upstream, pipeline=lin.pipeline, downstream=lin.downstream)

    @strawberry.field
    async def entity(self, info: strawberry.Info) -> Entity | None:
        """The entity this feature joins on (batched via DataLoader)."""
        ctx: GraphQLContext = info.context
        ent = ctx.stores.registry.entity(self.entity_name)
        if ent is None:
            return None
        return Entity(name=ent.name, join_keys=ent.join_keys, description=ent.description)

    # Internal handle to the source model (not exposed as a field).
    _def: strawberry.Private[FeatureDef]

    @classmethod
    def from_def(cls, d: FeatureDef) -> Feature:
        """Build a GraphQL Feature from a store FeatureDef."""
        return cls(
            name=d.name,
            version=d.version,
            entity_name=d.entity,
            description=d.description or None,
            owner=d.owner,
            ttl=d.ttl,
            status=d.status,
            _def=d,
        )


@strawberry.type
class Entity:
    """A join target with its features."""

    name: str
    join_keys: list[str]
    description: str = ""

    @strawberry.field
    def features(self, info: strawberry.Info) -> list[Feature]:
        """All features that join on this entity."""
        ctx: GraphQLContext = info.context
        return [Feature.from_def(f) for f in ctx.stores.registry.features_for_entity(self.name)]


@strawberry.type
class FeatureVector:
    """A point-in-time feature vector for one entity row."""

    entity_key: str
    values: JSON
    event_timestamp: datetime | None


@strawberry.type
class DriftReport:
    """Distribution drift report."""

    feature: str
    window: str
    psi: float
    ks_p_value: float
    status: str
    computed_at: datetime


@strawberry.type
class FeatureHealth:
    """Operational health of a feature."""

    feature: str
    freshness_seconds: float
    online_row_count: int
    null_rate: float
    status: str


@strawberry.type
class FeatureEdge:
    """A single edge in a paginated feature list."""

    node: Feature


@strawberry.type
class FeatureConnection:
    """Paginated feature list (Relay-style edges)."""

    edges: list[FeatureEdge]
    total_count: int


# -- inputs ------------------------------------------------------------------
@strawberry.input
class FeatureFilter:
    """Filter for feature discovery."""

    domain: str | None = None
    tier: str | None = None
    owner: str | None = None


@strawberry.input
class EntityRowInput:
    """A single entity row for feature serving."""

    entity: str
    key: str


@strawberry.input
class FeatureRequestInput:
    """Self-serve request for a new feature (creates a PR)."""

    name: str
    entity: str
    description: str
    owner: str
    domain: str = "general"


@strawberry.type
class FeatureRequest:
    """Result of a self-serve feature request."""

    name: str
    status: str
    pull_request_url: str | None


@strawberry.type
class BackfillJob:
    """A triggered backfill run."""

    feature: str
    version: str
    dag_run_id: str
    status: str
