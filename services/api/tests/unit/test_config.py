import pytest

from heloyu.core.config import Settings


def test_settings_read_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")
    settings = Settings(_env_file=None)
    assert str(settings.database_url) == "postgresql+asyncpg://u:p@db:5432/x"
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_production_matching_requires_ai() -> None:
    with pytest.raises(ValueError, match="Production matching"):
        Settings(
            _env_file=None,
            environment="production",
            campus_hash_key="x" * 40,
            matching_enabled=True,
            ai_profile_provider="off",
        )
