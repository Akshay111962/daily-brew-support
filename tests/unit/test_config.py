import pytest

from daily_brew.core.config import APISettings, Settings


def test_default_level(tmp_path, monkeypatch):
    monkeypatch.delenv("DAILY_BREW_LOG_LEVEL", raising=False)
    assert Settings.load(tmp_path / ".env").log_level == "INFO"


def test_environment_overrides_file(tmp_path, monkeypatch):
    monkeypatch.delenv("DAILY_BREW_LOG_LEVEL", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("DAILY_BREW_LOG_LEVEL=debug", encoding="utf-8")
    assert Settings.load(env_file).log_level == "DEBUG"
    monkeypatch.setenv("DAILY_BREW_LOG_LEVEL", "WARNING")
    assert Settings.load(env_file).log_level == "WARNING"


def test_invalid_level(tmp_path, monkeypatch):
    monkeypatch.setenv("DAILY_BREW_LOG_LEVEL", "invalid")
    with pytest.raises(ValueError, match="DAILY_BREW_LOG_LEVEL"):
        Settings.load(tmp_path / ".env")


def test_api_settings_defaults_and_validation(tmp_path, monkeypatch):
    for key in ("DAILY_BREW_API_KEY", "DAILY_BREW_RATE_LIMIT_PER_MINUTE"):
        monkeypatch.delenv(key, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("DAILY_BREW_API_KEY=  \n", encoding="utf-8")
    loaded = APISettings.load(env_file)
    assert loaded.api_key is None and loaded.rate_limit_per_minute == 30

    monkeypatch.setenv("DAILY_BREW_API_KEY", "secret-token")
    monkeypatch.setenv("DAILY_BREW_RATE_LIMIT_PER_MINUTE", "15")
    configured = APISettings.load(env_file)
    assert configured.api_key == "secret-token"
    assert configured.rate_limit_per_minute == 15
    assert "secret-token" not in repr(configured)

    monkeypatch.setenv("DAILY_BREW_RATE_LIMIT_PER_MINUTE", "0")
    with pytest.raises(ValueError, match="DAILY_BREW_RATE_LIMIT_PER_MINUTE"):
        APISettings.load(env_file)
