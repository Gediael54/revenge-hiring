import pytest
from pydantic import HttpUrl, SecretStr, ValidationError

from app.shared.settings import Settings, get_settings

URL = "https://project.supabase.co"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    get_settings.cache_clear()
    for name in ["SUPABASE_URL", "SUPABASE_JWT_SECRET", "SUPABASE_JWT_AUDIENCE", "SUPABASE_JWKS_TTL_SECONDS"]:
        monkeypatch.delenv(name, raising=False)


def test_production_needs_only_the_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", URL)
    settings = get_settings()
    assert str(settings.supabase_url) == URL + "/"
    assert settings.supabase_jwt_secret is None
    assert settings.supabase_jwt_audience == "authenticated"
    assert settings.supabase_jwks_ttl_seconds == 600
    assert get_settings() is settings


def test_everything_can_be_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "http://127.0.0.1:54321")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "from-env")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "other")
    monkeypatch.setenv("SUPABASE_JWKS_TTL_SECONDS", "60")
    settings = get_settings()
    assert settings.supabase_jwt_secret is not None
    assert settings.supabase_jwt_secret.get_secret_value() == "from-env"
    assert settings.supabase_jwt_audience == "other"
    assert settings.supabase_jwks_ttl_seconds == 60


@pytest.mark.parametrize("value", [None, "", "not a url", "ftp://project.supabase.co"])
def test_missing_or_bad_url_fails(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    if value is not None:
        monkeypatch.setenv("SUPABASE_URL", value)
    with pytest.raises(ValidationError):
        get_settings()


@pytest.mark.parametrize(("name", "value"), [("SUPABASE_JWT_SECRET", ""), ("SUPABASE_JWKS_TTL_SECONDS", "0")])
def test_bad_optional_values_fail(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        get_settings()


def test_secret_is_not_printed() -> None:
    settings = Settings(supabase_url=HttpUrl(URL), supabase_jwt_secret=SecretStr("do-not-print"))
    assert "do-not-print" not in repr(settings)
