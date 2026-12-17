"""Reads settings from environment variables (or a local .env file).

Keeping the token out of the code means the repo can be public without
leaking the secret that controls the bot.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    database_path: str
    notion_token: str | None
    notion_database_id: str | None


def load_config() -> Config:
    load_dotenv()  # Reads .env if present; real environment variables win.
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or token == "paste-your-token-here":
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and "
            "paste in the token you got from @BotFather."
        )
    database_path = os.getenv("DATABASE_PATH", "workouts.db").strip() or "workouts.db"
    # Both optional: when unset, Notion sync just stays off and nothing else changes.
    notion_token = os.getenv("NOTION_TOKEN", "").strip() or None
    notion_database_id = os.getenv("NOTION_DATABASE_ID", "").strip() or None
    return Config(
        token=token,
        database_path=database_path,
        notion_token=notion_token,
        notion_database_id=notion_database_id,
    )
