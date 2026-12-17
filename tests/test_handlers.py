"""Tests for the /log conversation, using fake Telegram objects.

We don't talk to Telegram here. Instead, small stand-ins record what the bot
would have sent, so we can check each step returns the right next state.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot import handlers
from bot.db import Database
from bot.parsing import SetEntry

USER_ID = 42


@pytest.fixture
def context():
    db = Database(":memory:")
    yield SimpleNamespace(bot_data={"db": db}, user_data={})
    db.close()


def message_update(text):
    message = SimpleNamespace(text=text, reply_text=AsyncMock())
    return SimpleNamespace(
        message=message, callback_query=None, effective_user=SimpleNamespace(id=USER_ID)
    )


def button_update(data):
    query = SimpleNamespace(data=data, answer=AsyncMock(), edit_message_text=AsyncMock())
    return SimpleNamespace(
        message=None, callback_query=query, effective_user=SimpleNamespace(id=USER_ID)
    )


def run(coro):
    return asyncio.run(coro)


def button_labels(markup):
    return [button.text for row in markup.inline_keyboard for button in row]


def test_log_shows_muscle_groups(context):
    update = message_update("/log")
    assert run(handlers.log_command(update, context)) == handlers.CHOOSING_GROUP
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "Chest" in button_labels(markup)


def test_choosing_group_with_no_exercises_offers_add(context):
    update = button_update("group:Chest")
    assert run(handlers.group_chosen(update, context)) == handlers.CHOOSING_EXERCISE
    text = update.callback_query.edit_message_text.call_args.args[0]
    markup = update.callback_query.edit_message_text.call_args.kwargs["reply_markup"]
    assert "no Chest exercises yet" in text
    assert "➕ Add exercise" in button_labels(markup)


def test_adding_an_exercise_asks_for_a_photo_or_note(context):
    context.user_data["group"] = "Chest"
    run(handlers.add_exercise_pressed(button_update("add_ex"), context))
    update = message_update("Bench Press")
    assert run(handlers.exercise_name_received(update, context)) == handlers.ADDING_EXTRA
    assert "exercise_id" in context.user_data


def test_skipping_extra_shows_the_exercise_as_a_button(context):
    context.user_data["group"] = "Chest"
    run(handlers.add_exercise_pressed(button_update("add_ex"), context))
    run(handlers.exercise_name_received(message_update("Bench Press"), context))
    update = message_update("/skip")
    assert run(handlers.extra_skipped(update, context)) == handlers.CHOOSING_EXERCISE
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "Bench Press" in button_labels(markup)


def test_adding_a_note_marks_the_exercise_in_the_list(context):
    context.user_data["group"] = "Chest"
    run(handlers.add_exercise_pressed(button_update("add_ex"), context))
    run(handlers.exercise_name_received(message_update("Bench Press"), context))
    update = message_update("Cable station 2")
    assert run(handlers.extra_note_received(update, context)) == handlers.CHOOSING_EXERCISE
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "📝 Bench Press" in button_labels(markup)


def test_adding_a_photo_marks_the_exercise_in_the_list(context):
    context.user_data["group"] = "Chest"
    run(handlers.add_exercise_pressed(button_update("add_ex"), context))
    run(handlers.exercise_name_received(message_update("Bench Press"), context))
    photo = SimpleNamespace(file_id="big_photo_id")
    update = SimpleNamespace(
        message=SimpleNamespace(photo=[photo], reply_text=AsyncMock()),
        callback_query=None,
        effective_user=SimpleNamespace(id=USER_ID),
    )
    assert run(handlers.extra_photo_received(update, context)) == handlers.CHOOSING_EXERCISE
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "📷 Bench Press" in button_labels(markup)


def test_duplicate_exercise_name_asks_again(context):
    context.user_data["group"] = "Chest"
    context.bot_data["db"].add_exercise(USER_ID, "Chest", "Bench Press")
    update = message_update("bench press")
    assert run(handlers.exercise_name_received(update, context)) == handlers.ADDING_EXERCISE
    assert "already have" in update.message.reply_text.call_args.args[0]


def test_cannot_pick_another_users_exercise(context):
    other = context.bot_data["db"].add_exercise(999, "Chest", "Bench Press")
    update = button_update(f"ex:{other.id}")
    assert run(handlers.exercise_chosen(update, context)) == handlers.ConversationHandler.END
    assert "exercise_id" not in context.user_data


@pytest.fixture
def bench(context):
    """A user who has picked Chest -> Bench Press."""
    exercise = context.bot_data["db"].add_exercise(USER_ID, "Chest", "Bench Press")
    context.user_data["group"] = "Chest"
    update = button_update(f"ex:{exercise.id}")
    assert run(handlers.exercise_chosen(update, context)) == handlers.CHOOSING_MODE
    return exercise


def test_single_set_flow_saves_each_set(context, bench):
    run(handlers.single_mode(button_update("mode:single"), context))
    first = message_update("60 10")
    assert run(handlers.single_set_received(first, context)) == handlers.ENTERING_SINGLE
    second = message_update("62.5x8")
    run(handlers.single_set_received(second, context))
    assert "Set 2 saved: 62.5 kg × 8" in second.message.reply_text.call_args.args[0]
    assert context.bot_data["db"].list_sets(USER_ID, bench.id) == [
        SetEntry(60, 10),
        SetEntry(62.5, 8),
    ]


def test_single_set_syncs_to_notion_when_configured(context, bench):
    notion = SimpleNamespace(create_set=AsyncMock(return_value="page-1"))
    context.bot_data["notion"] = notion
    run(handlers.single_mode(button_update("mode:single"), context))
    run(handlers.single_set_received(message_update("60 10"), context))

    notion.create_set.assert_awaited_once()
    exercise, logged_set = notion.create_set.call_args.args
    assert exercise.id == bench.id
    assert logged_set.weight == 60

    [saved] = context.bot_data["db"].list_logged_sets(USER_ID, bench.id)
    assert saved.notion_page_id == "page-1"


def test_single_set_typo_asks_again_without_saving(context, bench):
    update = message_update("sixty ten")
    assert run(handlers.single_set_received(update, context)) == handlers.ENTERING_SINGLE
    assert context.bot_data["db"].list_sets(USER_ID, bench.id) == []


def test_multi_set_flow_confirms_before_saving(context, bench):
    run(handlers.multi_mode(button_update("mode:multi"), context))
    update = message_update("60 10\n60 8\n62.5 6")
    assert run(handlers.multi_sets_received(update, context)) == handlers.CONFIRMING_MULTI
    assert "3 sets" in update.message.reply_text.call_args.args[0]
    assert context.bot_data["db"].list_sets(USER_ID, bench.id) == []  # not yet saved

    assert run(handlers.save_multi(button_update("multi:save"), context)) == handlers.CHOOSING_MODE
    assert len(context.bot_data["db"].list_sets(USER_ID, bench.id)) == 3


def test_multi_set_re_enter_discards_pending(context, bench):
    run(handlers.multi_sets_received(message_update("60 10"), context))
    assert run(handlers.redo_multi(button_update("multi:redo"), context)) == handlers.ENTERING_MULTI
    assert "pending_sets" not in context.user_data
    assert context.bot_data["db"].list_sets(USER_ID, bench.id) == []


def test_multi_set_error_names_the_bad_line(context, bench):
    update = message_update("60 10\noops")
    assert run(handlers.multi_sets_received(update, context)) == handlers.ENTERING_MULTI
    assert "Set 2" in update.message.reply_text.call_args.args[0]


def test_done_shows_summary_and_ends(context, bench):
    run(handlers.single_set_received(message_update("60 10"), context))
    run(handlers.single_set_received(message_update("60 8"), context))
    update = button_update("done")
    assert run(handlers.done(update, context)) == handlers.ConversationHandler.END
    summary = update.callback_query.edit_message_text.call_args.args[0]
    assert "Bench Press: 60×10, 60×8" in summary
    assert context.user_data == {}


def test_change_exercise_goes_back_to_exercise_list(context, bench):
    update = button_update("change_ex")
    assert run(handlers.change_exercise(update, context)) == handlers.CHOOSING_EXERCISE
