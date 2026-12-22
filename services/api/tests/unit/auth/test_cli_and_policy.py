import base64
import json

import pytest

from heloyu import cli
from heloyu.core.config import Settings
from heloyu.core.errors import AppError
from heloyu.integrations.auth_provider import GoTrueClient
from heloyu.modules.auth.service import AuthService, enabled_providers

PROD_KEY = "x" * 48  # production refuses the development Campus key


def test_generated_auth_keys_have_one_signing_key_and_a_verify_only_service_key() -> None:
    settings = cli.auth_key_settings()
    keys = json.loads(settings["AUTH_JWT_KEYS"])
    signing = [k for k in keys if "sign" in k["key_ops"]]
    assert len(signing) == 1
    assert signing[0]["alg"] == "ES256"
    assert signing[0]["kty"] == "EC"
    service = next(k for k in keys if k["kty"] == "oct")
    assert service["key_ops"] == ["verify"]
    assert service["k"] == settings["AUTH_SERVICE_KEY"]
    assert len(base64.urlsafe_b64decode(settings["AUTH_SERVICE_KEY"] + "==")) == 32
    assert cli.auth_key_settings()["AUTH_SERVICE_KEY"] != settings["AUTH_SERVICE_KEY"]


def test_cli_prints_env_lines_and_rejects_unknown_commands(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["heloyu.cli", "gen-auth-keys"]) == 0
    names = [line.split("=", 1)[0] for line in capsys.readouterr().out.splitlines()]
    assert names == ["AUTH_JWT_KEYS", "AUTH_SERVICE_KEY", "AUTH_LEGACY_JWT_SECRET", "AUTH_DB_PASSWORD"]
    assert cli.main(["heloyu.cli", "nope"]) == 2


def service(environment: str, providers: list[str]) -> AuthService:
    settings = Settings(
        _env_file=None,
        environment=environment,
        auth_oauth_providers=providers,
        campus_hash_key=PROD_KEY,
        ai_profile_provider="off",
    )
    return AuthService(None, None, GoTrueClient(settings), settings, "1.2.3.4", lambda m: None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("environment", "providers", "provider", "allowed"),
    [
        ("production", ["google"], "google", True),
        ("production", [], "google", False),
        ("production", ["keycloak"], "keycloak", False),  # the mock provider never outside tests
        ("development", ["keycloak"], "keycloak", False),
        ("test", ["keycloak"], "keycloak", True),
        ("test", ["github"], "github", False),  # not a supported provider even if configured
    ],
)
def test_oauth_provider_allow_list(
    environment: str, providers: list[str], provider: str, allowed: bool
) -> None:
    auth = service(environment, providers)
    if allowed:
        assert "/authorize?provider=" in auth.oauth_authorize_url(provider, "c" * 43)
    else:
        with pytest.raises(AppError) as raised:
            auth.oauth_authorize_url(provider, "c" * 43)
        assert raised.value.code == "provider_unavailable"


def test_enabled_providers_lists_only_what_the_app_may_offer() -> None:
    production = Settings(
        _env_file=None,
        environment="production",
        auth_oauth_providers="google,keycloak,github",
        campus_hash_key=PROD_KEY,
        ai_profile_provider="off",
    )
    assert enabled_providers(production) == ["google"]
    test_env = Settings(_env_file=None, environment="test", auth_oauth_providers="keycloak,apple")
    assert enabled_providers(test_env) == ["keycloak", "apple"]


def test_comma_separated_settings() -> None:
    settings = Settings(_env_file=None, auth_oauth_providers="google, apple,", cors_origins="http://a")
    assert settings.auth_oauth_providers == ["google", "apple"]
    assert not settings.is_production


def test_production_refuses_a_missing_or_weak_campus_hash_key() -> None:
    with pytest.raises(ValueError, match="CAMPUS_HASH_KEY"):
        Settings(_env_file=None, environment="production")
    with pytest.raises(ValueError, match="CAMPUS_HASH_KEY"):
        Settings(_env_file=None, environment="production", campus_hash_key="too-short")


def test_development_and_test_may_use_the_built_in_campus_key() -> None:
    for environment in ("development", "test"):
        settings = Settings(_env_file=None, environment=environment)
        assert settings.campus_hash_key.get_secret_value()
