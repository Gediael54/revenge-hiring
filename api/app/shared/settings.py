"""Settings read from environment variables; nothing secret has a default."""

from functools import lru_cache

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

JWKS_PATH = "/auth/v1/.well-known/jwks.json"


class Settings(BaseSettings):
    """Runtime configuration of the API."""

    model_config = SettingsConfigDict(frozen=True, extra="ignore")

    # Project URL (public). Its JWKS holds the public keys that sign user tokens (ES256/RS256).
    supabase_url: HttpUrl
    # Legacy HS256 secret. Only the local Supabase (development, CI) signs with it; unset in production.
    supabase_jwt_secret: SecretStr | None = Field(default=None, min_length=1)
    # The project's public (anon) key: database calls send it with the user's own token, so RLS applies.
    # Public, like the site's NEXT_PUBLIC_SUPABASE_ANON_KEY; without it the database endpoints answer 503.
    supabase_anon_key: str | None = Field(default=None, min_length=1)
    # Audience Supabase Auth puts in tokens of signed-in users.
    supabase_jwt_audience: str = Field(default="authenticated", min_length=1)
    # How long the fetched JWKS is trusted before it is fetched again.
    supabase_jwks_ttl_seconds: float = Field(default=600, gt=0)

    # Starts the robot when a person adds a job (app/modules/jobs/robot.py); unset: wait for the daily run.
    robot_github_token: SecretStr | None = Field(default=None, min_length=1)
    robot_repository: str | None = Field(default=None, pattern=r"^[\w.-]+/[\w.-]+$")

    @property
    def jwks_url(self) -> str:
        """Where the project publishes its signing keys."""
        return str(self.supabase_url).rstrip("/") + JWKS_PATH


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Settings loaded once per process; a FastAPI dependency so tests can override it."""
    return Settings()
