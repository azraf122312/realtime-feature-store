"""Construct application stores, wiring real backends with graceful fallback."""

from __future__ import annotations

from app.config import settings
from app.context import AppStores
from app.observability import log
from app.store.monitoring import MonitoringStore
from app.store.registry import Registry
from app.store.serving import ServingStore


async def build_stores() -> AppStores:
    """Build the long-lived store singletons for the app lifespan.

    Connects to Redis when reachable; otherwise falls back to an in-memory
    serving store (controlled by ``allow_in_memory_fallback``) so the API and
    its tests run without external dependencies.
    """
    registry = Registry.from_repo(settings.feast_repo_path)

    redis_client: object | None = None
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.redis_url, decode_responses=True)
        await client.ping()
        redis_client = client
        log.info("redis_connected", url=settings.redis_url)
    except Exception as exc:  # noqa: BLE001 - degrade gracefully
        if not settings.allow_in_memory_fallback:
            raise
        log.warning("redis_unavailable_using_memory", error=str(exc))

    serving = ServingStore(redis_client=redis_client)
    monitoring = MonitoringStore()
    return AppStores(registry=registry, serving=serving, monitoring=monitoring)
