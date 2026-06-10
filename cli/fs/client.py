"""Thin GraphQL client for the feature-store CLI (stdlib only).

Kept dependency-free (urllib) so ``fs`` installs fast and runs anywhere a data
scientist has Python. Auth is via the ``FS_API_KEY`` env var or ``--api-key``.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, cast


class GraphQLError(RuntimeError):
    """Raised when the GraphQL endpoint returns errors or is unreachable."""


class FeatureStoreClient:
    """Minimal GraphQL-over-HTTP client."""

    def __init__(self, endpoint: str | None = None, api_key: str | None = None) -> None:
        self.endpoint = endpoint or os.environ.get("FS_ENDPOINT", "http://localhost:8000/graphql")
        self.api_key = api_key or os.environ.get("FS_API_KEY")

    def execute(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        """Execute a GraphQL query and return the ``data`` payload."""
        body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        req = urllib.request.Request(self.endpoint, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - trusted endpoint
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:  # pragma: no cover - network
            raise GraphQLError(f"cannot reach {self.endpoint}: {exc}") from exc
        if payload.get("errors"):
            raise GraphQLError(json.dumps(payload["errors"], indent=2))
        return cast("dict[str, Any]", payload["data"])
