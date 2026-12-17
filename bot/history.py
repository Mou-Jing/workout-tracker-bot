"""The /history conversation: review, edit, and delete logged exercises and sets.

Separate from bot/handlers.py (the /log conversation) so each command's flow
stays small and easy to follow on its own.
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

from bot.db import MUSCLE_GROUPS, Database, Exercise, LoggedSet
from bot.parsing import format_weight, parse_set

# Same intentional per_message=False tradeoff as bot/handlers.py.
warnings.filterwarnings("ignore", message=".*per_message=False", category=PTBUserWarning)

# Conversation states
(
    CHOOSING_GROUP,
    CHOOSING_EXERCISE,
    VIEWING_SETS,
    SET_ACTIONS,
    EDITING_SET,
    CONFIRMING_DELETE_SET,
    RENAMING_EXERCISE,
    CONFIRMING_DELETE_EXERCISE,
) = range(8)

GROUP_PREFIX = "hg:"
EXERCISE_PREFIX = "he:"
SET_PREFIX = "hs:"
BACK_TO_GROUPS = "hb:groups"
BACK_TO_EXERCISES = "hb:exercises"
BACK_TO_SETS = "hb:sets"
RENAME_EXERCISE = "h:rename"
DELETE_EXERCISE = "h:delex"
CONFIRM_DELETE_EXERCISE = "h:delex:yes"
EDIT_SET = "h:editset"
DELETE_SET = "h:delset"
CONFIRM_DELETE_SET = "h:delset:yes"
STOP = "h:stop"


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.bot_data["db"]


# ---- keyboards -------------------------------------------------------------


def groups_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(group, callback_data=GROUP_PREFIX + group)
        for group in MUSCLE_GROUPS
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("✖ Stop", callback_data=STOP)])
    return InlineKeyboardMarkup(rows)


def exercises_keyboard(exercises: list[Exercise]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(e.name, callback_data=f"{EXERCISE_PREFIX}{e.id}")]
        for e in exercises
    ]
    rows.append([InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_GROUPS)])
    return InlineKeyboardMarkup(rows)


def set_button_label(index: int, logged_set: LoggedSet) -> str:
    date = logged_set.logged_at.split(" ")[0]  # "2026-12-14 21:00:00" -> "2026-12-14"
    return f"{index}. {format_weight(logged_set.weight)}×{logged_set.reps} ({date})"


def sets_keyboard(sets: list[LoggedSet]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(set_button_label(i, s), callback_data=f"{SET_PREFIX}{s.id}")]
        for i, s in enumerate(sets, start=1)
    ]
    rows.append(
        [
            InlineKeyboardButton("✏️ Rename exercise", callback_data=RENAME_EXERCISE),
            InlineKeyboardButton("🗑 Delete exercise", callback_data=DELETE_EXERCISE),
        ]
    )
    rows.append([InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_EXERCISES)])
    return InlineKeyboardMarkup(rows)


def sets_text(exercise_name: str, sets: list[LoggedSet]) -> str:
    if not sets:
        return f"No sets logged for {exercise_name} yet."
    return f"{exercise_name}: tap a set to edit or delete it."


def set_actions_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✏️ Edit", callback_data=EDIT_SET),
                InlineKeyboardButton("🗑 Delete", callback_data=DELETE_SET),
            ],
            [InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_SETS)],
        ]
    )


def confirm_delete_keyboard(confirm_data: str, cancel_data: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Yes, delete", callback_data=confirm_data),
                InlineKeyboardButton("✖ No", callback_data=cancel_data),
            ]
        ]
    )


# ---- step: choose muscle group / exercise ----------------------------------


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    await update.message.reply_text(
        "Which muscle group do you want to review?", reply_markup=groups_keyboard()
    )
    return CHOOSING_GROUP


async def group_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    group = query.data.removeprefix(GROUP_PREFIX)
    context.user_data["group"] = group
    exercises = get_db(context).list_exercises(update.effective_user.id, group)
    if exercises:
        text = f"{group}: choose an exercise."
    else:
        text = f"You have no {group} exercises yet."
    await query.edit_message_text(text, reply_markup=exercises_keyboard(exercises))
    return CHOOSING_EXERCISE


async def back_to_groups(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Which muscle group do you want to review?", reply_markup=groups_keyboard()
    )
    return CHOOSING_GROUP


async def show_sets(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Shared by: choosing an exercise, and coming back from a set's action menu."""
    query = update.callback_query
    exercise_id = context.user_data["exercise_id"]
    exercise_name = context.user_data["exercise_name"]
    sets = get_db(context).list_logged_sets(update.effective_user.id, exercise_id)
    await query.edit_message_text(
        sets_text(exercise_name, sets), reply_markup=sets_keyboard(sets)
    )
    return VIEWING_SETS


async def exercise_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    exercise_id = int(query.data.removeprefix(EXERCISE_PREFIX))
    exercise = get_db(context).get_exercise(update.effective_user.id, exercise_id)
    if exercise is None:
        await query.edit_message_text("That exercise no longer exists. Send /history to start again.")
        return ConversationHandler.END
    context.user_data["exercise_id"] = exercise.id
    context.user_data["exercise_name"] = exercise.name
    return await show_sets(update, context)


async def back_to_exercises(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    group = context.user_data["group"]
    exercises = get_db(context).list_exercises(update.effective_user.id, group)
    text = f"{group}: choose an exercise." if exercises else f"You have no {group} exercises yet."
    await query.edit_message_text(text, reply_markup=exercises_keyboard(exercises))
    return CHOOSING_EXERCISE


# ---- step: pick a set, then edit or delete it ------------------------------


async def set_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    set_id = int(query.data.removeprefix(SET_PREFIX))
    logged_set = get_db(context).get_set(update.effective_user.id, set_id)
    if logged_set is None:
        await query.edit_message_text("That set no longer exists. Send /history to start again.")
        return ConversationHandler.END
    context.user_data["set_id"] = logged_set.id
    date = logged_set.logged_at.split(" ")[0]
    await query.edit_message_text(
        f"{format_weight(logged_set.weight)} kg × {logged_set.reps} ({date})",
        reply_markup=set_actions_keyboard(),
    )
    return SET_ACTIONS


async def back_to_sets(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    return await show_sets(update, context)


async def edit_set_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Send the new weight and reps, for example 60 10. Send /cancel to stop."
    )
    return EDITING_SET


async def edit_set_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        entry = parse_set(update.message.text)
    except ValueError as error:
        await update.message.reply_text(f"{error} Try again, or send /cancel.")
        return EDITING_SET
    db = get_db(context)
    db.update_set(update.effective_user.id, context.user_data["set_id"], entry)
    exercise_id = context.user_data["exercise_id"]
    exercise_name = context.user_data["exercise_name"]
    sets = db.list_logged_sets(update.effective_user.id, exercise_id)
    await update.message.reply_text(
        f"✅ Updated to {entry}.\n\n{sets_text(exercise_name, sets)}",
        reply_markup=sets_keyboard(sets),
    )
    return VIEWING_SETS


async def delete_set_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "Delete this set? This can't be undone.",
        reply_markup=confirm_delete_keyboard(CONFIRM_DELETE_SET, BACK_TO_SETS),
    )
    return CONFIRMING_DELETE_SET


async def delete_set_confirmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    get_db(context).delete_set(update.effective_user.id, context.user_data["set_id"])
    return await show_sets(update, context)


# ---- rename / delete the exercise -------------------------------------------


async def rename_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        f"Send the new name for {context.user_data['exercise_name']}. Send /cancel to stop."
    )
    return RENAMING_EXERCISE


async def rename_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db = get_db(context)
    exercise_id = context.user_data["exercise_id"]
    try:
        exercise = db.rename_exercise(update.effective_user.id, exercise_id, update.message.text)
    except ValueError as error:
        await update.message.reply_text(f"{error} Try another name, or send /cancel.")
        return RENAMING_EXERCISE
    context.user_data["exercise_name"] = exercise.name
    sets = db.list_logged_sets(update.effective_user.id, exercise_id)
    await update.message.reply_text(
        f"✅ Renamed to {exercise.name}.\n\n{sets_text(exercise.name, sets)}",
        reply_markup=sets_keyboard(sets),
    )
    return VIEWING_SETS


async def delete_exercise_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    name = context.user_data["exercise_name"]
    exercise_id = context.user_data["exercise_id"]
    set_count = len(get_db(context).list_logged_sets(update.effective_user.id, exercise_id))
    await query.edit_message_text(
        f"Delete {name} and all {set_count} logged sets for it? This can't be undone.",
        reply_markup=confirm_delete_keyboard(CONFIRM_DELETE_EXERCISE, BACK_TO_SETS),
    )
    return CONFIRMING_DELETE_EXERCISE


async def delete_exercise_confirmed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    get_db(context).delete_exercise(update.effective_user.id, context.user_data["exercise_id"])
    await query.edit_message_text("🗑 Exercise deleted.")
    return await back_to_exercises(update, context)


# ---- leaving the conversation ----------------------------------------------


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()
    text = "Stopped. Send /history to look again."
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text)
    else:
        await update.message.reply_text(text)
    return ConversationHandler.END


def build_history_conversation() -> ConversationHandler:
    text = filters.TEXT & ~filters.COMMAND
    return ConversationHandler(
        entry_points=[CommandHandler("history", history_command)],
        states={
            CHOOSING_GROUP: [CallbackQueryHandler(group_chosen, pattern=f"^{GROUP_PREFIX}")],
            CHOOSING_EXERCISE: [
                CallbackQueryHandler(exercise_chosen, pattern=f"^{EXERCISE_PREFIX}"),
                CallbackQueryHandler(back_to_groups, pattern=f"^{BACK_TO_GROUPS}$"),
            ],
            VIEWING_SETS: [
                CallbackQueryHandler(set_chosen, pattern=f"^{SET_PREFIX}"),
                CallbackQueryHandler(rename_pressed, pattern=f"^{RENAME_EXERCISE}$"),
                CallbackQueryHandler(delete_exercise_pressed, pattern=f"^{DELETE_EXERCISE}$"),
                CallbackQueryHandler(back_to_exercises, pattern=f"^{BACK_TO_EXERCISES}$"),
            ],
            SET_ACTIONS: [
                CallbackQueryHandler(edit_set_pressed, pattern=f"^{EDIT_SET}$"),
                CallbackQueryHandler(delete_set_pressed, pattern=f"^{DELETE_SET}$"),
                CallbackQueryHandler(back_to_sets, pattern=f"^{BACK_TO_SETS}$"),
            ],
            EDITING_SET: [MessageHandler(text, edit_set_received)],
            CONFIRMING_DELETE_SET: [
                CallbackQueryHandler(delete_set_confirmed, pattern=f"^{CONFIRM_DELETE_SET}$"),
                CallbackQueryHandler(back_to_sets, pattern=f"^{BACK_TO_SETS}$"),
            ],
            RENAMING_EXERCISE: [MessageHandler(text, rename_received)],
            CONFIRMING_DELETE_EXERCISE: [
                CallbackQueryHandler(delete_exercise_confirmed, pattern=f"^{CONFIRM_DELETE_EXERCISE}$"),
                CallbackQueryHandler(back_to_sets, pattern=f"^{BACK_TO_SETS}$"),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", stop),
            CallbackQueryHandler(stop, pattern=f"^{STOP}$"),
        ],
        allow_reentry=True,
        per_message=False,
    )
