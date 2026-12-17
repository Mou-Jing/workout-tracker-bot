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
from bot.exercise_display import exercise_label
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
    EXERCISE_INFO,
    EDITING_NOTE,
    EDITING_PHOTO,
) = range(11)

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
INFO = "h:info"
EDIT_NOTE = "h:editnote"
CLEAR_NOTE = "h:clearnote"
EDIT_PHOTO = "h:editphoto"
CLEAR_PHOTO = "h:clearphoto"
STOP = "h:stop"


def get_db(context: ContextTypes.DEFAULT_TYPE) -> Database:
    return context.bot_data["db"]


def get_notion(context: ContextTypes.DEFAULT_TYPE):
    return context.bot_data.get("notion")


def current_exercise(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> Exercise:
    return get_db(context).get_exercise(user_id, context.user_data["exercise_id"])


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
        [InlineKeyboardButton(exercise_label(e), callback_data=f"{EXERCISE_PREFIX}{e.id}")]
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
            InlineKeyboardButton("ℹ️ Note & photo", callback_data=INFO),
        ]
    )
    rows.append([InlineKeyboardButton("🗑 Delete exercise", callback_data=DELETE_EXERCISE)])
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


def info_text(exercise: Exercise) -> str:
    note = exercise.note or "No note set."
    photo = "A photo is saved." if exercise.photo_file_id else "No photo saved."
    return f"{exercise.name}\n\nNote: {note}\n{photo}"


def info_keyboard(exercise: Exercise) -> InlineKeyboardMarkup:
    note_row = [InlineKeyboardButton("✏️ Edit note", callback_data=EDIT_NOTE)]
    if exercise.note:
        note_row.append(InlineKeyboardButton("🗑 Clear note", callback_data=CLEAR_NOTE))
    photo_label = "📷 Replace photo" if exercise.photo_file_id else "📷 Add photo"
    photo_row = [InlineKeyboardButton(photo_label, callback_data=EDIT_PHOTO)]
    if exercise.photo_file_id:
        photo_row.append(InlineKeyboardButton("🗑 Clear photo", callback_data=CLEAR_PHOTO))
    return InlineKeyboardMarkup(
        [note_row, photo_row, [InlineKeyboardButton("⬅ Back", callback_data=BACK_TO_SETS)]]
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
    if exercise.photo_file_id:
        await context.bot.send_photo(chat_id=query.message.chat_id, photo=exercise.photo_file_id)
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
    user_id = update.effective_user.id
    set_id = context.user_data["set_id"]
    db.update_set(user_id, set_id, entry)
    exercise_id = context.user_data["exercise_id"]
    exercise_name = context.user_data["exercise_name"]
    notion = get_notion(context)
    if notion is not None:
        logged_set = db.get_set(user_id, set_id)
        exercise = db.get_exercise(user_id, exercise_id)
        if logged_set.notion_page_id:
            await notion.update_set(logged_set.notion_page_id, exercise, logged_set)
        else:
            page_id = await notion.create_set(exercise, logged_set)
            if page_id:
                db.set_notion_page_id(user_id, logged_set.id, page_id)
    sets = db.list_logged_sets(user_id, exercise_id)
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
    db = get_db(context)
    user_id = update.effective_user.id
    set_id = context.user_data["set_id"]
    notion = get_notion(context)
    if notion is not None:
        logged_set = db.get_set(user_id, set_id)
        if logged_set and logged_set.notion_page_id:
            await notion.archive_page(logged_set.notion_page_id)
    db.delete_set(user_id, set_id)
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


async def info_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    exercise = current_exercise(context, update.effective_user.id)
    await query.edit_message_text(info_text(exercise), reply_markup=info_keyboard(exercise))
    return EXERCISE_INFO


async def show_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Shared by: after editing/clearing a note or photo, go back to the info screen."""
    exercise = current_exercise(context, update.effective_user.id)
    text, markup = info_text(exercise), info_keyboard(exercise)
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=markup)
    else:
        await update.message.reply_text(text, reply_markup=markup)
    return EXERCISE_INFO


async def edit_note_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Send the new note. Send /cancel to stop.")
    return EDITING_NOTE


async def note_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    db = get_db(context)
    try:
        db.set_exercise_note(
            update.effective_user.id, context.user_data["exercise_id"], update.message.text
        )
    except ValueError as error:
        await update.message.reply_text(f"{error} Try again, or send /cancel.")
        return EDITING_NOTE
    return await show_info(update, context)


async def clear_note_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    get_db(context).set_exercise_note(
        update.effective_user.id, context.user_data["exercise_id"], None
    )
    return await show_info(update, context)


async def edit_photo_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Send the new photo. Send /cancel to stop.")
    return EDITING_PHOTO


async def photo_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    photo_file_id = update.message.photo[-1].file_id
    get_db(context).set_exercise_photo(
        update.effective_user.id, context.user_data["exercise_id"], photo_file_id
    )
    return await show_info(update, context)


async def clear_photo_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    get_db(context).set_exercise_photo(
        update.effective_user.id, context.user_data["exercise_id"], None
    )
    return await show_info(update, context)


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
    db = get_db(context)
    user_id = update.effective_user.id
    exercise_id = context.user_data["exercise_id"]
    notion = get_notion(context)
    if notion is not None:
        for logged_set in db.list_logged_sets(user_id, exercise_id):
            if logged_set.notion_page_id:
                await notion.archive_page(logged_set.notion_page_id)
    db.delete_exercise(user_id, exercise_id)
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
                CallbackQueryHandler(info_pressed, pattern=f"^{INFO}$"),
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
            EXERCISE_INFO: [
                CallbackQueryHandler(edit_note_pressed, pattern=f"^{EDIT_NOTE}$"),
                CallbackQueryHandler(clear_note_pressed, pattern=f"^{CLEAR_NOTE}$"),
                CallbackQueryHandler(edit_photo_pressed, pattern=f"^{EDIT_PHOTO}$"),
                CallbackQueryHandler(clear_photo_pressed, pattern=f"^{CLEAR_PHOTO}$"),
                CallbackQueryHandler(back_to_sets, pattern=f"^{BACK_TO_SETS}$"),
            ],
            EDITING_NOTE: [MessageHandler(text, note_received)],
            EDITING_PHOTO: [MessageHandler(filters.PHOTO, photo_received)],
        },
        fallbacks=[
            CommandHandler("cancel", stop),
            CallbackQueryHandler(stop, pattern=f"^{STOP}$"),
        ],
        allow_reentry=True,
        per_message=False,
    )
