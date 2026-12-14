"""Entry point: `python -m bot.main` starts the bot."""

import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from bot.config import load_config

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
# httpx logs every request to Telegram, which drowns out useful messages.
logging.getLogger("httpx").setLevel(logging.WARNING)

WELCOME = (
    "Hi! I help you log your workouts.\n\n"
    "/log - log a workout\n"
    "/help - show this message"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(WELCOME)


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    return app


def main() -> None:
    config = load_config()
    app = build_application(config.token)
    # Polling: the bot repeatedly asks Telegram "any new messages?".
    # Simple to run anywhere, no public URL needed.
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
