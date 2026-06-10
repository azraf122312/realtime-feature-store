"""Domain models shared across the store layer (Pydantic, fully typed)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class FieldSpec(BaseModel):
    """A single field in a feature's schema."""

    name: str
    type: str
    description: str = ""


class Lineage(BaseModel):
    """Upstream/downstream lineage for a feature."""

    upstream: list[str] = Field(default_factory=list)
    pipeline: str | None = None
    downstream: list[str] = Field(default_factory=list)


class FeatureDef(BaseModel):
    """A versioned feature definition, parsed from a feature YAML contract."""

    name: str
    version: str
    entity: str
    description: str = ""
    owner: str | None = None
    ttl: str | None = None
    status: str = "draft"
    tags: dict[str, str] = Field(default_factory=dict)
    schema_fields: list[FieldSpec] = Field(default_factory=list, alias="schema")
    lineage: Lineage | None = None
    links: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}

    @property
    def domain(self) -> str | None:
        """Return the feature's domain tag, if present."""
        return self.tags.get("domain")

    @property
    def tier(self) -> str | None:
        """Return the criticality tier tag, if present."""
        return self.tags.get("criticality")


class EntityDef(BaseModel):
    """An entity (join target) in the feature store."""

    name: str
    join_keys: list[str]
    description: str = ""


class FeatureValue(BaseModel):
    """A point-in-time feature vector for one entity row."""

    entity_key: str
    values: dict[str, float | int | str | None]
    event_timestamp: datetime | None = None


class DriftReport(BaseModel):
    """Distribution drift statistics for a feature over a window."""

    feature: str
    window: str
    psi: float
    ks_p_value: float
    status: str  # "ok" | "warn" | "drift"
    computed_at: datetime


class FeatureHealth(BaseModel):
    """Operational health of a feature."""

    feature: str
    freshness_seconds: float
    online_row_count: int
    null_rate: float
    status: str  # "healthy" | "degraded" | "stale"
