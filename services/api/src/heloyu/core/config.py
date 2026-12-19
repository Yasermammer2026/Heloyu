from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, PostgresDsn, RedisDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split_csv(value: object) -> object:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables (see docs/environment.md)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: PostgresDsn = Field(
        default=PostgresDsn("postgresql+asyncpg://heloyu:heloyu@localhost:5432/heloyu"),
    )
    redis_url: RedisDsn = Field(default=RedisDsn("redis://localhost:6379/0"))
    celery_broker_url: RedisDsn = Field(default=RedisDsn("redis://localhost:6379/1"))
    celery_result_backend: RedisDsn = Field(default=RedisDsn("redis://localhost:6379/2"))

    # Comma-separated in the environment, e.g. "http://localhost:3001,http://localhost:8081".
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3001", "http://localhost:8081"],
    )
    # Only behind a trusted reverse proxy: take the client IP from X-Forwarded-For (rate limits, audit).
    trust_forwarded_for: bool = False

    # --- Authentication provider (GoTrue, ADR 0001). Server-side only; never sent to clients. ---
    auth_url: str = "http://localhost:9999"  # how the API reaches GoTrue
    auth_public_url: str = "http://localhost:9999"  # how a phone's browser reaches GoTrue (OAuth redirects)
    auth_jwt_issuer: str = "http://localhost:9999"
    auth_jwt_audience: str = "authenticated"
    # Verify-only symmetric key (base64url) GoTrue accepts for service_role admin calls.
    auth_service_key: SecretStr = SecretStr("")
    auth_service_key_id: str = "heloyu-api-service"
    auth_timeout_seconds: float = 10.0
    auth_access_token_ttl_seconds: int = 900
    # External providers offered to clients; each must also be enabled in GoTrue.
    # "keycloak" is the test-only mock provider and is refused outside ENVIRONMENT=test.
    auth_oauth_providers: Annotated[list[str], NoDecode] = Field(default_factory=list)
    app_auth_redirect: str = "heloyu://auth/callback"

    # --- Email (Heloyu sends all account email itself; ADR 0001). ---
    email_provider: Literal["smtp", "resend"] = "smtp"
    email_from: str = "Heloyu <no-reply@heloyu.local>"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    resend_api_key: SecretStr = SecretStr("")
    app_link_base: str = "heloyu://"

    # --- Account policy (development proposals; retention pending legal review). ---
    minimum_age: int = 18
    verification_ttl_seconds: int = 24 * 3600
    verification_max_attempts: int = 5
    deletion_grace_days: int = 14

    @field_validator("cors_origins", "auth_oauth_providers", mode="before")
    @classmethod
    def _split(cls, value: object) -> object:
        return _split_csv(value)

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
