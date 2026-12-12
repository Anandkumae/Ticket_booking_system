from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_SECRET_PLACEHOLDERS = {
    "change-this-in-production-use-a-long-random-secret",
    "dev-only-secret-key-change-before-production-32chars",
    "secret",
    "changeme",
}


def normalize_database_url(database_url: str) -> str:
    """Select the installed psycopg 3 driver for provider PostgreSQL URLs."""
    for scheme in ("postgres://", "postgresql://"):
        if database_url.startswith(scheme):
            return "postgresql+psycopg://" + database_url[len(scheme) :]
    return database_url


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Event Ticket Booking System"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        default="postgresql+psycopg://ticket_user:ticket_password@localhost:5433/ticket_booking"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800

    secret_key: str = Field(default="change-this-in-production-use-a-long-random-secret")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Reject weak secrets or debug mode outside local development/test."""
        env = self.app_env.strip().lower()
        if env not in {"development", "test"}:
            if (
                self.secret_key in _INSECURE_SECRET_PLACEHOLDERS
                or len(self.secret_key.encode("utf-8")) < 32
            ):
                raise ValueError(
                    "SECRET_KEY must be a non-default secret of at least 32 bytes "
                    f"in '{self.app_env}' environment."
                )
            if env == "production" and self.debug:
                raise ValueError("DEBUG must be false in production.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env parsing runs once per process."""
    return Settings()
