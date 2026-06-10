"""Integration tests through the FastAPI app (exercises startup wiring + auth)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """A TestClient that runs the app lifespan (builds in-memory stores)."""
    with TestClient(app) as c:
        yield c


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_graphql_discovery_through_app(client: TestClient) -> None:
    resp = client.post(
        "/graphql",
        json={"query": "{ features { totalCount edges { node { name } } } }"},
        headers={"X-API-Key": "local-dev-key"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]["features"]
    assert data["totalCount"] >= 1
    assert any(e["node"]["name"] == "user_7d_spend" for e in data["edges"])


def test_graphql_entities_through_app(client: TestClient) -> None:
    resp = client.post(
        "/graphql",
        json={"query": "{ entities { name joinKeys } }"},
        headers={"X-API-Key": "local-dev-key"},
    )
    assert resp.status_code == 200
    entities = resp.json()["data"]["entities"]
    assert {"name": "user", "joinKeys": ["user_id"]} in entities
