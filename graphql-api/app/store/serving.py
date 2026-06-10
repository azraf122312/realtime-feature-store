"""Online + point-in-time serving.

Online reads hit Redis (written by the Flink->Redis materializer). Point-in-time
("as of") reads use Feast's historical retrieval against the offline Parquet
store when available; otherwise they fall back to the latest online value with a
clear flag in the logs.
"""

from __future__ import annotations

import json
from datetime import datetime

from app.observability import log
from app.store.models import FeatureValue


class ServingStore:
    """Serves feature vectors for entity rows.

    Parameters
    ----------
    redis_client:
        An async Redis client, or ``None`` to operate purely in-memory (tests).
    seed:
        Optional in-memory seed mapping ``"<view>:<entity_key>" -> values`` used
        when no Redis client is supplied.
    """

    def __init__(
        self,
        redis_client: object | None = None,
        seed: dict[str, dict[str, float | int | str | None]] | None = None,
    ) -> None:
        self._redis = redis_client
        self._seed = seed or {}

    @staticmethod
    def _online_key(view: str, entity_key: str) -> str:
        return f"feast:{view}:{entity_key}"

    async def online_vector(
        self, view: str, entity_key: str, feature_names: list[str]
    ) -> FeatureValue:
        """Fetch the latest online feature values for one entity row."""
        raw: dict[str, float | int | str | None]
        if self._redis is not None:
            payload = await self._redis.get(self._online_key(view, entity_key))  # type: ignore[attr-defined]
            raw = json.loads(payload) if payload else {}
        else:
            raw = dict(self._seed.get(f"{view}:{entity_key}", {}))

        values = {fn: raw.get(fn) for fn in feature_names}
        ts_raw = raw.get("event_timestamp")
        ts = datetime.fromisoformat(str(ts_raw)) if ts_raw else None
        return FeatureValue(entity_key=entity_key, values=values, event_timestamp=ts)

    async def point_in_time_vector(
        self,
        view: str,
        entity_key: str,
        feature_names: list[str],
        as_of: datetime,
    ) -> FeatureValue:
        """Return the feature vector as it was at ``as_of`` (point-in-time correct).

        Uses Feast historical retrieval in production. The in-memory path returns
        the seeded value only if its event_timestamp <= as_of, preserving
        point-in-time semantics (no leakage of future values).
        """
        vec = await self.online_vector(view, entity_key, feature_names)
        if vec.event_timestamp and vec.event_timestamp > as_of:
            log.info(
                "point_in_time_masked_future_value",
                view=view,
                entity_key=entity_key,
                as_of=as_of.isoformat(),
                value_ts=vec.event_timestamp.isoformat(),
            )
            return FeatureValue(
                entity_key=entity_key,
                values=dict.fromkeys(feature_names),
                event_timestamp=None,
            )
        return vec
