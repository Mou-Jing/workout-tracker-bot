"""The /log conversation: muscle group -> exercise -> log sets.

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
from bot.exercise_display import exercise_label
from bot.parsing import SetEntry, format_weight, parse_set, parse_sets

# We mix button taps and typed messages in one conversation, so we track it per
# chat and user (per_message=False). The library warns about that combination
# in case it was a mistake; here it is intended.
warnings.filterwarnings("ignore", message=".*per_message=False", category=PTBUserWarning)

# Conversation states
(
    CHOOSING_GROUP,
    CHOOSING_EXERCISE,
    ADDING_EXERCISE,
    ADDING_EXTRA,
    CHOOSING_MODE,
    ENTERING_SINGLE,
    ENTERING_MULTI,
    CONFIRMING_MULTI,
) = range(8)

# Button "callback data": the hidden value Telegram sends back when a button is tapped
GROUP_PREFIX = "group:"
EXERCISE_PREFIX = "ex:"
ADD_EXERCISE = "add_ex"
BACK_TO_GROUPS = "back:groups"
CANCEL = "cancel"
MODE_SINGLE = "mode:single"
MODE_MULTI = "mode:multi"
SAVE_MULTI = "multi:save"
REDO_MULTI = "multi:redo"
CHANGE_EXERCISE = "change_ex"
DONE = "done"

MULTI_EXAMPLE = "60 10\n60 8\n62.5 6"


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
        [InlineKeyboardButton(exercise_label(e), callback_data=f"{EXERCISE_PREFIX}{e.id}")]
        for e in exercises
    ]
    rows.append([InlineKeyboardButton("➕ Add exercise", callback_data=ADD_EXERCISE)])
    rows.append([InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_GROUPS)])
    return InlineKeyboardMarkup(rows)


def mode_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("Single set", callback_data=MODE_SINGLE),
                InlineKeyboardButton("Multiple sets", callback_data=MODE_MULTI),
            ],
            [InlineKeyboardButton("⬅ Change exercise", callback_data=CHANGE_EXERCISE)],
            [InlineKeyboardButton("✅ Done", callback_data=DONE)],
        ]
    )


def after_single_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("⬅ Change exercise", callback_data=CHANGE_EXERCISE)],
            [InlineKeyboardButton("✅ Done", callback_data=DONE)],
        ]
    )


def confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Save", callback_data=SAVE_MULTI),
                InlineKeyboardButton("✏️ Re-enter", callback_data=REDO_MULTI),
            ],
            [InlineKeyboardButton("✖ Cancel", callback_data=CANCEL)],
        ]
    )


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
    context.user_data["exercise_id"] = exercise.id
    await update.message.reply_text(
        f"Added {exercise.name} to {group}. Different machines for the same exercise can "
        "have different weights, want to add a photo or a short note (e.g. which machine) "
        "to tell them apart later?\n\nSend a photo, send text for a note, or /skip."
    )
    return ADDING_EXTRA


async def extra_photo_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db = get_db(context)
    user_id = update.effective_user.id
    exercise_id = context.user_data["exercise_id"]
    photo_file_id = update.message.photo[-1].file_id  # largest size Telegram sent
    exercise = db.set_exercise_photo(user_id, exercise_id, photo_file_id)
    exercises = db.list_exercises(user_id, context.user_data["group"])
    await update.message.reply_text(
        f"📷 Photo saved for {exercise.name}. Choose an exercise:",
        reply_markup=exercises_keyboard(exercises),
    )
    return CHOOSING_EXERCISE


async def extra_note_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db = get_db(context)
    user_id = update.effective_user.id
    exercise_id = context.user_data["exercise_id"]
    try:
        exercise = db.set_exercise_note(user_id, exercise_id, update.message.text)
    except ValueError as error:
        await update.message.reply_text(f"{error} Try again, or send /skip.")
        return ADDING_EXTRA
    exercises = db.list_exercises(user_id, context.user_data["group"])
    await update.message.reply_text(
        f"📝 Note saved for {exercise.name}. Choose an exercise:",
        reply_markup=exercises_keyboard(exercises),
    )
    return CHOOSING_EXERCISE


async def extra_skipped(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db = get_db(context)
    user_id = update.effective_user.id
    group = context.user_data["group"]
    await update.message.reply_text(
        "No problem. Choose an exercise:",
        reply_markup=exercises_keyboard(db.list_exercises(user_id, group)),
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
    context.user_data["exercise_name"] = exercise.name
    await query.edit_message_text(
        f"{exercise.name}: how do you want to log?", reply_markup=mode_keyboard()
    )
    return CHOOSING_MODE


async def change_exercise(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    group = context.user_data.get("group")
    if group is None:  # e.g. an old button after the bot restarted
        await query.edit_message_text(
            "Which muscle group are you training?", reply_markup=groups_keyboard()
        )
        return CHOOSING_GROUP
    exercises = get_db(context).list_exercises(update.effective_user.id, group)
    await query.edit_message_text(
        exercises_text(group, exercises), reply_markup=exercises_keyboard(exercises)
    )
    return CHOOSING_EXERCISE


# ---- step: log sets --------------------------------------------------------


async def save_sets(
    update: Update, context: ContextTypes.DEFAULT_TYPE, entries: list[SetEntry]
) -> int:
    """Saves sets and remembers them for the end-of-workout summary.

    Returns how many sets of this exercise were logged in this /log session.
    """
    user_id = update.effective_user.id
    exercise_id = context.user_data["exercise_id"]
    db = get_db(context)
    new_sets = db.add_sets(user_id, exercise_id, entries)
    notion = context.bot_data.get("notion")
    if notion is not None:
        exercise = db.get_exercise(user_id, exercise_id)
        for logged_set in new_sets:
            page_id = await notion.create_set(exercise, logged_set)
            if page_id:
                db.set_notion_page_id(user_id, logged_set.id, page_id)
    session = context.user_data.setdefault("session", {})  # exercise name -> sets
    logged = session.setdefault(context.user_data["exercise_name"], [])
    logged.extend(entries)
    return len(logged)


async def single_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        f"{context.user_data['exercise_name']}: send one set as weight and reps, "
        "for example 60 10 (60 kg for 10 reps). For bodyweight, use 0."
    )
    return ENTERING_SINGLE


async def single_set_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        entry = parse_set(update.message.text)
    except ValueError as error:
        await update.message.reply_text(str(error))
        return ENTERING_SINGLE
    set_number = await save_sets(update, context, [entry])
    await update.message.reply_text(
        f"✅ Set {set_number} saved: {entry}.\nSend your next set, or tap a button.",
        reply_markup=after_single_keyboard(),
    )
    return ENTERING_SINGLE


async def multi_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        f"{context.user_data['exercise_name']}: send all your sets in one message, "
        f"one set per line, weight then reps:\n\n{MULTI_EXAMPLE}"
    )
    return ENTERING_MULTI


async def multi_sets_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        entries = parse_sets(update.message.text)
    except ValueError as error:
        await update.message.reply_text(f"{error}\nPlease send all the sets again.")
        return ENTERING_MULTI
    context.user_data["pending_sets"] = entries
    lines = "\n".join(f"{i}. {entry}" for i, entry in enumerate(entries, start=1))
    await update.message.reply_text(
        f"{context.user_data['exercise_name']}, {len(entries)} sets:\n{lines}\n\nSave these?",
        reply_markup=confirm_keyboard(),
    )
    return CONFIRMING_MULTI


async def save_multi(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    entries = context.user_data.pop("pending_sets", [])
    await save_sets(update, context, entries)
    name = context.user_data["exercise_name"]
    await query.edit_message_text(
        f"✅ Saved {len(entries)} sets of {name}. Log more?", reply_markup=mode_keyboard()
    )
    return CHOOSING_MODE


async def redo_multi(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    context.user_data.pop("pending_sets", None)
    await query.edit_message_text(f"OK, send your sets again, one per line:\n\n{MULTI_EXAMPLE}")
    return ENTERING_MULTI


def workout_summary(session: dict[str, list[SetEntry]]) -> str:
    if not session:
        return "No sets logged this time. Send /log whenever you're ready."
    lines = ["💪 Workout saved!"]
    for name, entries in session.items():
        sets_text = ", ".join(f"{format_weight(e.weight)}×{e.reps}" for e in entries)
        lines.append(f"{name}: {sets_text}")
    return "\n".join(lines)


async def done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(workout_summary(context.user_data.get("session", {})))
    context.user_data.clear()
    return ConversationHandler.END


# ---- leaving the conversation ----------------------------------------------


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    text = "Stopped. Sets you already saved are kept. Send /log to start again."
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text)
    else:
        await update.message.reply_text(text)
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
            ADDING_EXTRA: [
                MessageHandler(filters.PHOTO, extra_photo_received),
                MessageHandler(text, extra_note_received),
                CommandHandler("skip", extra_skipped),
            ],
            CHOOSING_MODE: [
                CallbackQueryHandler(single_mode, pattern=f"^{MODE_SINGLE}$"),
                CallbackQueryHandler(multi_mode, pattern=f"^{MODE_MULTI}$"),
            ],
            ENTERING_SINGLE: [MessageHandler(text, single_set_received)],
            ENTERING_MULTI: [MessageHandler(text, multi_sets_received)],
            CONFIRMING_MULTI: [
                CallbackQueryHandler(save_multi, pattern=f"^{SAVE_MULTI}$"),
                CallbackQueryHandler(redo_multi, pattern=f"^{REDO_MULTI}$"),
            ],
        },
        # Fallbacks work from any step:
        fallbacks=[
            CallbackQueryHandler(change_exercise, pattern=f"^{CHANGE_EXERCISE}$"),
            CallbackQueryHandler(done, pattern=f"^{DONE}$"),
            CommandHandler("cancel", cancel),
            CallbackQueryHandler(cancel, pattern=f"^{CANCEL}$"),
        ],
        allow_reentry=True,  # sending /log again restarts from the top
        per_message=False,
    )
