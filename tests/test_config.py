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
    monkeypatch.delenv("NOTION_TOKEN", raising=False)
    monkeypatch.delenv("NOTION_DATABASE_ID", raising=False)
    config = load_config()
    assert config.token == "123:abc"
    assert config.database_path == "workouts.db"
    assert config.notion_token is None
    assert config.notion_database_id is None


def test_reads_notion_settings_when_set(monkeypatch):
    monkeypatch.setattr("bot.config.load_dotenv", lambda: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("NOTION_TOKEN", "secret_abc")
    monkeypatch.setenv("NOTION_DATABASE_ID", "db123")
    config = load_config()
    assert config.notion_token == "secret_abc"
    assert config.notion_database_id == "db123"
