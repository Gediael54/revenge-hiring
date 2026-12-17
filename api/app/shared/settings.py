"""Settings read from environment variables; nothing secret has a default."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration of the API."""

    model_config = SettingsConfigDict(frozen=True, extra="ignore")

    # Same secret the database uses to check tokens (Supabase: Project Settings -> API -> JWT secret).
    supabase_jwt_secret: SecretStr = Field(min_length=1)
    # Audience Supabase Auth puts in tokens of signed-in users.
    supabase_jwt_audience: str = Field(default="authenticated", min_length=1)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Settings loaded once per process; a FastAPI dependency so tests can override it."""
    return Settings()
