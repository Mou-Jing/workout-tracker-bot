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


def load_config() -> Config:
    load_dotenv()  # Reads .env if present; real environment variables win.
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or token == "paste-your-token-here":
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Copy .env.example to .env and "
            "paste in the token you got from @BotFather."
        )
    database_path = os.getenv("DATABASE_PATH", "workouts.db").strip() or "workouts.db"
    return Config(token=token, database_path=database_path)
