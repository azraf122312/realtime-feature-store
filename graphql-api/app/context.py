"""Per-request GraphQL context: stores, dataloaders, and the authenticated team.

No global mutable state lives in resolvers. Everything they need is constructed
here per request and reached via ``info.context``.
"""

from __future__ import annotations

from dataclasses import dataclass

from strawberry.dataloader import DataLoader
from strawberry.fastapi import BaseContext

from app.store.models import FeatureDef
from app.store.monitoring import MonitoringStore
from app.store.registry import Registry
from app.store.serving import ServingStore


@dataclass
class AppStores:
    """Long-lived store singletons shared across requests (read-only)."""

    registry: Registry
    serving: ServingStore
    monitoring: MonitoringStore


class GraphQLContext(BaseContext):
    """Request-scoped context attached to every resolver via ``info.context``."""

    def __init__(self, stores: AppStores, team: str | None) -> None:
        super().__init__()
        self.stores = stores
        self.team = team
        # DataLoader batches feature lookups to prevent N+1 across nested
        # Entity -> features resolution.
        self.feature_loader: DataLoader[tuple[str, str | None], FeatureDef | None] = DataLoader(
            load_fn=self._batch_load_features
        )

    async def _batch_load_features(
        self, keys: list[tuple[str, str | None]]
    ) -> list[FeatureDef | None]:
        """Batch-resolve (name, version) -> FeatureDef in a single pass."""
        reg = self.stores.registry
        return [reg.feature(name, version) for (name, version) in keys]
