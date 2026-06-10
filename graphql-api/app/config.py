"""Application configuration, loaded from environment with sane local defaults."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the GraphQL API.

    Values are read from environment variables; see docker-compose.yml for the
    local wiring. Secrets (API keys) are expected from Vault/SecretsManager in
    production and are never hardcoded.
    """

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    redis_url: str = "redis://localhost:6379/0"
    feast_registry: str = "postgresql://feast:feast@localhost:5432/feast_registry"
    feast_repo_path: str = "feast/feature_repo"

    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = "graphql-api"

    log_level: str = "INFO"
    # Comma-separated "team:apikey" pairs for local dev; prod pulls from Vault.
    api_keys: str = "fraud-team:local-dev-key"

    # Use the in-memory registry seeded from feature YAML when Feast/Redis are
    # unavailable (unit tests, local exploration). Auto-detected at startup.
    allow_in_memory_fallback: bool = True

    def parsed_api_keys(self) -> dict[str, str]:
        """Return a mapping of api_key -> team name."""
        out: dict[str, str] = {}
        for pair in self.api_keys.split(","):
            pair = pair.strip()
            if not pair:
                continue
            team, _, key = pair.partition(":")
            out[key] = team
        return out


settings = Settings()
