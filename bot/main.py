"""Entry point: `python -m bot.main` starts the bot."""

import logging

from telegram import BotCommand, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from bot.config import load_config
from bot.db import Database
from bot.export import export_command
from bot.handlers import build_log_conversation, cancel, expired_button
from bot.history import build_history_conversation
from bot.notion_sync import NotionSync

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
# httpx logs every request to Telegram, which drowns out useful messages.
logging.getLogger("httpx").setLevel(logging.WARNING)

# The single place that lists every user-facing command. Adding a command
# here also adds it to Telegram's "Menu" button (via post_init below) and to
# the /help text, so a new feature never has to be wired up in two places.
COMMANDS = [
    ("log", "log a workout"),
    ("history", "review, edit, or delete logged exercises and sets"),
    ("export", "download your logged sets as a CSV file"),
    ("cancel", "stop what you're doing"),
    ("help", "show this message"),
]

WELCOME = "Hi! I help you log your workouts.\n\n" + "\n".join(
    f"/{command} - {description}" for command, description in COMMANDS
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(WELCOME)


async def register_commands(app: Application) -> None:
    """Tells Telegram which commands to show in the chat's Menu button."""
    await app.bot.set_my_commands(
        [BotCommand(command, description) for command, description in COMMANDS]
    )


def build_application(
    token: str, db: Database, notion: NotionSync | None = None
) -> Application:
    app = Application.builder().token(token).post_init(register_commands).build()
    app.bot_data["db"] = db  # shared with every handler via context.bot_data
    app.bot_data["notion"] = notion  # None when the user hasn't set up Notion sync
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(build_log_conversation())
    app.add_handler(build_history_conversation())
    app.add_handler(CommandHandler("export", export_command))
    # Only reached when no conversation is active:
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(expired_button))
    return app


def main() -> None:
    config = load_config()
    db = Database(config.database_path)
    notion = None
    if config.notion_token and config.notion_database_id:
        notion = NotionSync(config.notion_token, config.notion_database_id)
    app = build_application(config.token, db, notion)
    # Polling: the bot repeatedly asks Telegram "any new messages?".
    # Simple to run anywhere, no public URL needed.
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
