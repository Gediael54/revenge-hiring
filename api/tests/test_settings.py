import pytest
from pydantic import SecretStr, ValidationError

from app.shared.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def fresh_settings_cache() -> None:
    get_settings.cache_clear()


def test_reads_the_secret_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "from-env")
    settings = get_settings()
    assert settings.supabase_jwt_secret.get_secret_value() == "from-env"
    assert settings.supabase_jwt_audience == "authenticated"
    assert get_settings() is settings


def test_audience_can_be_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "from-env")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "other")
    assert get_settings().supabase_jwt_audience == "other"


@pytest.mark.parametrize("value", [None, ""])
def test_missing_secret_fails(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    monkeypatch.delenv("SUPABASE_JWT_SECRET", raising=False)
    if value is not None:
        monkeypatch.setenv("SUPABASE_JWT_SECRET", value)
    with pytest.raises(ValidationError):
        get_settings()


def test_secret_is_not_printed() -> None:
    settings = Settings(supabase_jwt_secret=SecretStr("do-not-print"))
    assert "do-not-print" not in repr(settings)
