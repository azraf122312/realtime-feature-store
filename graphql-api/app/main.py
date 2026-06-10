"""FastAPI application exposing the GraphQL feature-store API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from strawberry.fastapi import GraphQLRouter

from app.bootstrap import build_stores
from app.context import AppStores, GraphQLContext
from app.middleware.auth import resolve_team
from app.observability import configure_logging, configure_tracing, log
from app.schema import schema

_stores: AppStores | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Build stores on startup; they live for the process lifetime."""
    global _stores
    configure_logging()
    _stores = await build_stores()
    log.info("api_started")
    yield
    log.info("api_stopping")


async def get_context(request: Request) -> GraphQLContext:
    """Build the per-request GraphQL context with auth + stores."""
    assert _stores is not None, "stores not initialized"
    team = resolve_team(request.headers.get("X-API-Key"))
    return GraphQLContext(stores=_stores, team=team)


graphql_app: GraphQLRouter = GraphQLRouter(schema, context_getter=get_context)  # type: ignore[arg-type]

app = FastAPI(title="Feature Store GraphQL API", version="1.0.0", lifespan=lifespan)
app.include_router(graphql_app, prefix="/graphql")
configure_tracing(app)


@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}
