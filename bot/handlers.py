"""The /log conversation: muscle group -> exercise.

python-telegram-bot's ConversationHandler remembers which step each user is
on (their "state") and sends each new message or button tap to the function
for that step. Each function returns the next state.
"""

import warnings

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.warnings import PTBUserWarning

from bot.db import MUSCLE_GROUPS, Database, Exercise

# We mix button taps and typed messages in one conversation, so we track it per
# chat and user (per_message=False). The library warns about that combination
# in case it was a mistake; here it is intended.
warnings.filterwarnings("ignore", message=".*per_message=False", category=PTBUserWarning)

# Conversation states
CHOOSING_GROUP, CHOOSING_EXERCISE, ADDING_EXERCISE = range(3)

# Button "callback data": the hidden value Telegram sends back when a button is tapped
GROUP_PREFIX = "group:"
EXERCISE_PREFIX = "ex:"
ADD_EXERCISE = "add_ex"
BACK_TO_GROUPS = "back:groups"
CANCEL = "cancel"


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.bot_data["db"]


# ---- keyboards -------------------------------------------------------------


def groups_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(group, callback_data=GROUP_PREFIX + group)
        for group in MUSCLE_GROUPS
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]  # 2 per row
    rows.append([InlineKeyboardButton("✖ Cancel", callback_data=CANCEL)])
    return InlineKeyboardMarkup(rows)


def exercises_keyboard(exercises: list[Exercise]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(e.name, callback_data=f"{EXERCISE_PREFIX}{e.id}")]
        for e in exercises
    ]
    rows.append([InlineKeyboardButton("➕ Add exercise", callback_data=ADD_EXERCISE)])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_GROUPS)])
    return InlineKeyboardMarkup(rows)


def exercises_text(group: str, exercises: list[Exercise]) -> str:
    if exercises:
        return f"{group}: choose an exercise."
    return f"You have no {group} exercises yet. Tap ➕ Add exercise to create one."


# ---- step: choose muscle group --------------------------------------------


async def log_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text(
        "Which muscle group are you training?", reply_markup=groups_keyboard()
    )
    return CHOOSING_GROUP


async def group_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()  # stops the loading spinner on the button
    group = query.data.removeprefix(GROUP_PREFIX)
    context.user_data["group"] = group
    exercises = get_db(context).list_exercises(update.effective_user.id, group)
    await query.edit_message_text(
        exercises_text(group, exercises), reply_markup=exercises_keyboard(exercises)
    )
    return CHOOSING_EXERCISE


# ---- step: choose or add an exercise ---------------------------------------


async def back_to_groups(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Which muscle group are you training?", reply_markup=groups_keyboard()
    )
    return CHOOSING_GROUP


async def add_exercise_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    group = context.user_data["group"]
    await query.edit_message_text(
        f"Send me the name of your new {group} exercise (for example: Bench Press).\n"
        "Send /cancel to stop."
    )
    return ADDING_EXERCISE


async def exercise_name_received(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> int:
    group = context.user_data["group"]
    user_id = update.effective_user.id
    db = get_db(context)
    try:
        exercise = db.add_exercise(user_id, group, update.message.text)
    except ValueError as error:
        await update.message.reply_text(f"{error} Try another name, or send /cancel.")
        return ADDING_EXERCISE
    exercises = db.list_exercises(user_id, group)
    await update.message.reply_text(
        f"Added {exercise.name} to {group}. Choose an exercise:",
        reply_markup=exercises_keyboard(exercises),
    )
    return CHOOSING_EXERCISE


async def exercise_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    exercise_id = int(query.data.removeprefix(EXERCISE_PREFIX))
    exercise = get_db(context).get_exercise(update.effective_user.id, exercise_id)
    if exercise is None:
        await query.edit_message_text("That exercise no longer exists. Send /log to start again.")
        return ConversationHandler.END
    context.user_data["exercise_id"] = exercise.id
    await query.edit_message_text(
        f"{exercise.name} selected. Logging sets is coming in the next update!"
    )
    return ConversationHandler.END


# ---- leaving the conversation ----------------------------------------------


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text("Cancelled. Send /log to start again.")
    else:
        await update.message.reply_text("Cancelled. Send /log to start again.")
    return ConversationHandler.END


async def expired_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Old buttons from a finished conversation land here instead of doing nothing."""
    await update.callback_query.answer(
        "This menu has expired. Send /log to start again.", show_alert=True
    )


def build_log_conversation() -> ConversationHandler:
    text = filters.TEXT & ~filters.COMMAND
    return ConversationHandler(
        entry_points=[CommandHandler("log", log_command)],
        states={
            CHOOSING_GROUP: [
                CallbackQueryHandler(group_chosen, pattern=f"^{GROUP_PREFIX}"),
            ],
            CHOOSING_EXERCISE: [
                CallbackQueryHandler(exercise_chosen, pattern=f"^{EXERCISE_PREFIX}"),
                CallbackQueryHandler(add_exercise_pressed, pattern=f"^{ADD_EXERCISE}$"),
                CallbackQueryHandler(back_to_groups, pattern=f"^{BACK_TO_GROUPS}$"),
            ],
            ADDING_EXERCISE: [MessageHandler(text, exercise_name_received)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(cancel, pattern=f"^{CANCEL}$"),
        ],
        allow_reentry=True,  # sending /log again restarts from the top
        per_message=False,
    )
