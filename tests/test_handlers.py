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


def test_adding_an_exercise_shows_it_as_a_button(context):
    context.user_data["group"] = "Chest"
    run(handlers.add_exercise_pressed(button_update("add_ex"), context))
    update = message_update("Bench Press")
    assert run(handlers.exercise_name_received(update, context)) == handlers.CHOOSING_EXERCISE
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "Bench Press" in button_labels(markup)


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
