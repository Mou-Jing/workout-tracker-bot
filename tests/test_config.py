import pytest

from bot.config import load_config


def test_missing_token_exits_with_help(monkeypatch):
    monkeypatch.setattr("bot.config.load_dotenv", lambda: None)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="BotFather"):
        load_config()


def test_reads_token_and_default_db_path(monkeypatch):
    monkeypatch.setattr("bot.config.load_dotenv", lambda: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    config = load_config()
    assert config.token == "123:abc"
    assert config.database_path == "workouts.db"
