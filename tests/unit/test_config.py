import pytest

from daily_brew.core.config import Settings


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
