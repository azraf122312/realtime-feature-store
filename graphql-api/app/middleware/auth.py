"""API-key authentication.

Each team gets an API key (Vault-managed in prod). The key is presented via the
``X-API-Key`` header and resolved to a team name, which is attached to the
GraphQL context for attribution and authorization.
"""

from __future__ import annotations

from app.config import settings


def resolve_team(api_key: str | None) -> str | None:
    """Resolve an API key to a team name, or ``None`` if unknown/missing."""
    if not api_key:
        return None
    return settings.parsed_api_keys().get(api_key)
