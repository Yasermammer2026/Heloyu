from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, PostgresDsn, RedisDsn, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split_csv(value: object) -> object:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


DEV_CAMPUS_HASH_KEY = "development-and-test-only-campus-hash-key"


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
    # Revoking all sessions also covers tokens whose `iat`, from the auth server's clock, is up to this many
    # seconds ahead of ours. Sessions started through the API afterwards are exempted (keep_new_session).
    auth_revocation_skew_seconds: int = Field(default=2, ge=1, le=30)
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
    export_ttl_hours: int = 24  # how long a finished data export is kept
    export_link_minutes: int = 15  # each download link works once, for this long
    safety_record_retention_days: int = 365  # closed cases, their reports and history, after closure
    audit_retention_days: int = 365

    # --- Campus Connect (ACC-07). The membership period is a development proposal. ---
    campus_code_ttl_seconds: int = 600
    campus_membership_days: int = 365  # then the person verifies their university e-mail again
    # Keyed hash of institutional addresses (one address, one account) and of codes. Production must set
    # its own secret: without the key, a leaked hash can't be matched to an address by guessing.
    campus_hash_key: SecretStr = SecretStr(DEV_CAMPUS_HASH_KEY)

    # --- Private media storage (S3 API: SeaweedFS locally). Never exposed to the apps. ---
    s3_endpoint_url: str = "http://localhost:8333"
    s3_access_key: SecretStr = SecretStr("")
    s3_secret_key: SecretStr = SecretStr("")
    s3_bucket: str = "heloyu-local"
    s3_region: str = "us-east-1"
    photo_max_bytes: int = 5 * 1024 * 1024

    # Optional AI profile help (Phase 4.2, MAT-12/13); off unless set. "fake" is a deterministic stand-in for
    # development and tests; "openai" needs OPENAI_API_KEY (server only, never in an app).
    ai_profile_provider: Literal["off", "fake", "openai"] = "off"
    openai_api_key: SecretStr = SecretStr("")
    openai_profile_model: str = Field(default="gpt-6-luna", min_length=1, max_length=64)
    openai_profile_reasoning: Literal["none", "low", "medium"] = "none"
    ai_profile_wait_minutes: int = Field(default=10, ge=0, le=1440)
    ai_profile_retry_hours: int = Field(default=24, ge=1, le=168)
    ai_profile_timeout_seconds: float = Field(default=20, ge=1, le=60)
    ai_profile_max_output_tokens: int = Field(default=400, ge=100, le=2000)
    ai_profile_max_attempts: int = Field(default=3, ge=1, le=5)
    ai_profile_person_daily: int = Field(default=4, ge=1, le=50, description="Calls per person per day.")
    ai_questions_daily_calls: int = Field(default=2000, ge=0, le=100_000)
    ai_pages_daily_calls: int = Field(default=1000, ge=0, le=100_000)
    ai_profile_daily_calls: int = Field(
        default=500, ge=0, le=100_000, description="Calls per day, all people."
    )

    # Introductions (Phase 4.4). Matching is on in development and test and off in production until rooms
    # can carry messages (Phase 5, brief §2.10); unset means "on unless production". The numbers are the
    # proposed defaults (DEC-01, DEC-03), all configurable.
    matching_enabled: bool | None = None
    circle_limit: int = Field(default=2, ge=1)
    circle_backup_cooldown_hours: int = Field(default=24, ge=0)
    circle_backup_days: int = Field(default=0, ge=0)
    introduction_ttl_hours: int = Field(default=48, ge=1, le=24 * 14)
    introduction_cooldown_days: int = Field(default=90, ge=1, le=3650)
    introduction_expiries_before_pause: int = Field(default=2, ge=1, le=10)
    # Partner break (CIR-10): the normal limit counts partnerships where neither person is on a break;
    # the cap counts every partnership plus an open partner introduction. Proposed, configurable.
    partner_limit: int = Field(default=5, ge=1, description="Active partners (none on a break).")
    partner_cap: int = Field(default=7, ge=1, description="All partners, on a break or not.")

    @field_validator("cors_origins", "auth_oauth_providers", mode="before")
    @classmethod
    def _split(cls, value: object) -> object:
        return _split_csv(value)

    @model_validator(mode="after")
    def _production_secrets(self) -> "Settings":
        key = self.campus_hash_key.get_secret_value()
        if self.environment == "production" and (key == DEV_CAMPUS_HASH_KEY or len(key) < 32):
            raise ValueError(
                "CAMPUS_HASH_KEY must be set to a secret of at least 32 characters in production"
            )
        if self.is_production and self.matching_on and self.ai_profile_provider == "off":
            raise ValueError("Production matching requires an AI provider")
        if self.environment == "production" and self.ai_profile_provider == "fake":
            raise ValueError("AI_PROFILE_PROVIDER=fake is for development and tests only")
        if self.ai_profile_provider == "openai" and not self.openai_api_key.get_secret_value():
            raise ValueError("AI_PROFILE_PROVIDER=openai needs OPENAI_API_KEY")
        if self.partner_cap < self.partner_limit:
            raise ValueError("PARTNER_CAP must be at least PARTNER_LIMIT")
        return self

    @property
    def matching_on(self) -> bool:
        if self.matching_enabled is not None:
            return self.matching_enabled
        return self.environment != "production"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
