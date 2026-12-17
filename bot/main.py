"""Entry point: `python -m bot.main` starts the bot."""

import logging

from telegram import Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from bot.config import load_config
from bot.db import Database
from bot.handlers import build_log_conversation, cancel, expired_button
from bot.history import build_history_conversation

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
# httpx logs every request to Telegram, which drowns out useful messages.
logging.getLogger("httpx").setLevel(logging.WARNING)

WELCOME = (
    "Hi! I help you log your workouts.\n\n"
    "/log - log a workout\n"
    "/history - review, edit, or delete logged exercises and sets\n"
    "/cancel - stop what you're doing\n"
    "/help - show this message"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(WELCOME)


def build_application(token: str, db: Database) -> Application:
    app = Application.builder().token(token).build()
    app.bot_data["db"] = db  # shared with every handler via context.bot_data
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(build_log_conversation())
    app.add_handler(build_history_conversation())
    # Only reached when no conversation is active:
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(expired_button))
    return app


def main() -> None:
    config = load_config()
    db = Database(config.database_path)
    app = build_application(config.token, db)
    # Polling: the bot repeatedly asks Telegram "any new messages?".
    # Simple to run anywhere, no public URL needed.
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
