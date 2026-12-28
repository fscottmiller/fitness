"""Application settings.

`Settings` holds application settings; the APM agent opts in separately, from
the process environment only.
Required values have no default, so a missing one raises at boot rather than
silently degrading (an unset token must never mean "authenticate everyone").
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_TOKEN_LENGTH = 32


class Settings(BaseSettings):
    """Environment-backed configuration, read once at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    prengine_token: str
    """Bearer token guarding every /api and /mcp route. Required."""

    database_path: Path = Path("prengine.db")
    """Filesystem path of the SQLite database file."""

    hevy_api_key: str | None = None
    """Hevy API key. Optional: nothing calls Hevy in this milestone."""

    @field_validator("prengine_token")
    @classmethod
    def validate_prengine_token(cls, token: str) -> str:
        if len(token.strip()) < MIN_TOKEN_LENGTH:
            raise ValueError(
                f"PRENGINE_TOKEN must be at least {MIN_TOKEN_LENGTH} characters; "
                "generate one with: "
                "python -c 'import secrets; print(secrets.token_urlsafe(32))'"
            )
        return token


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings, constructing them on first use."""
    return Settings()


def initialize_apm() -> None:
    """Load the agent only when the process has a New Relic license key."""
    if not os.environ.get("NEW_RELIC_LICENSE_KEY", "").strip():
        return

    from newrelic import agent  # type: ignore[import-untyped]

    agent.global_settings().app_name = (
        os.environ.get("NEW_RELIC_APP_NAME", "").strip() or "fitness"
    )
    agent.initialize(str(Path(__file__).with_name("newrelic.ini")), ignore_errors=False)
