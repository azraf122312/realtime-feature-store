"""Feature registry: discovery of features and entities.

Reads the human-authored feature YAML contracts as the source of truth for
metadata/discovery. (Serving values come from the online/offline store.) This
mirrors how the Obsidian generator reads the same files, keeping docs and API in
lockstep.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import yaml

from app.observability import log
from app.store.models import EntityDef, FeatureDef


class Registry:
    """In-memory registry hydrated from feature YAML + entity definitions."""

    def __init__(self, features: list[FeatureDef], entities: list[EntityDef]) -> None:
        self._features = {(f.name, f.version): f for f in features}
        self._entities = {e.name: e for e in entities}

    # -- construction ---------------------------------------------------------
    @classmethod
    def from_repo(cls, repo_path: str | Path) -> Registry:
        """Build a registry by scanning a Feast feature_repo directory."""
        repo = Path(repo_path)
        features: list[FeatureDef] = []
        feature_dir = repo / "features"
        if feature_dir.is_dir():
            for yml in sorted(feature_dir.glob("*.yaml")):
                data = yaml.safe_load(yml.read_text(encoding="utf-8"))
                features.append(FeatureDef.model_validate(data))

        # Entities are declared in Python for Feast; we mirror the known one.
        # In production this reads from the Feast SQL registry.
        entities = [
            EntityDef(
                name="user",
                join_keys=["user_id"],
                description="An end user. Join key is a hashed, non-PII identifier.",
            )
        ]
        log.info("registry_loaded", features=len(features), entities=len(entities))
        return cls(features, entities)

    # -- queries --------------------------------------------------------------
    def features(
        self,
        *,
        domain: str | None = None,
        tier: str | None = None,
        owner: str | None = None,
    ) -> list[FeatureDef]:
        """Return features matching the optional filters (latest-first by name)."""

        def keep(f: FeatureDef) -> bool:
            if domain and f.domain != domain:
                return False
            if tier and f.tier != tier:
                return False
            return not (owner and f.owner != owner)

        return sorted(
            (f for f in self._features.values() if keep(f)),
            key=lambda f: (f.name, f.version),
        )

    def feature(self, name: str, version: str | None = None) -> FeatureDef | None:
        """Return a feature by name; latest version if none specified."""
        if version is not None:
            return self._features.get((name, version))
        candidates = [f for (n, _), f in self._features.items() if n == name]
        if not candidates:
            return None
        return max(candidates, key=lambda f: f.version)

    def entities(self) -> list[EntityDef]:
        """Return all registered entities."""
        return list(self._entities.values())

    def entity(self, name: str) -> EntityDef | None:
        """Return one entity by name."""
        return self._entities.get(name)

    def features_for_entity(self, entity_name: str) -> Iterable[FeatureDef]:
        """Return all features that join on the given entity."""
        return (f for f in self._features.values() if f.entity == entity_name)
