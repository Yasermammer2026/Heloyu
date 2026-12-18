import pytest

from heloyu.core.config import Settings


def test_settings_read_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")
    settings = Settings(_env_file=None)
    assert str(settings.database_url) == "postgresql+asyncpg://u:p@db:5432/x"
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
