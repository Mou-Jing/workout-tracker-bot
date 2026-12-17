"""Tests for the /history conversation, using fake Telegram objects.

Same approach as tests/test_handlers.py: small stand-ins record what the bot
would have sent, no real Telegram connection needed.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot import history
from bot.db import Database
from bot.parsing import SetEntry

USER_ID = 42


@pytest.fixture
def context():
    db = Database(":memory:")
    bot = SimpleNamespace(send_photo=AsyncMock())
    yield SimpleNamespace(bot_data={"db": db}, user_data={}, bot=bot)
    db.close()


def message_update(text):
    message = SimpleNamespace(text=text, reply_text=AsyncMock())
    return SimpleNamespace(
        message=message, callback_query=None, effective_user=SimpleNamespace(id=USER_ID)
    )


def button_update(data):
    query = SimpleNamespace(
        data=data,
        answer=AsyncMock(),
        edit_message_text=AsyncMock(),
        message=SimpleNamespace(chat_id=123),
    )
    return SimpleNamespace(
        message=None, callback_query=query, effective_user=SimpleNamespace(id=USER_ID)
    )


def run(coro):
    return asyncio.run(coro)


def button_labels(markup):
    return [button.text for row in markup.inline_keyboard for button in row]


@pytest.fixture
def bench(context):
    """A user with Chest -> Bench Press, with one logged set."""
    db = context.bot_data["db"]
    exercise = db.add_exercise(USER_ID, "Chest", "Bench Press")
    db.add_sets(USER_ID, exercise.id, [SetEntry(60, 10)])
    return exercise


def enter_sets_view(context, bench):
    run(history.group_chosen(button_update("hg:Chest"), context))
    run(history.exercise_chosen(button_update(f"he:{bench.id}"), context))


def test_history_shows_muscle_groups(context):
    update = message_update("/history")
    assert run(history.history_command(update, context)) == history.CHOOSING_GROUP
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert "Chest" in button_labels(markup)


def test_choosing_exercise_shows_its_sets(context, bench):
    update = button_update("hg:Chest")
    assert run(history.group_chosen(update, context)) == history.CHOOSING_EXERCISE
    update = button_update(f"he:{bench.id}")
    assert run(history.exercise_chosen(update, context)) == history.VIEWING_SETS
    text = update.callback_query.edit_message_text.call_args.args[0]
    markup = update.callback_query.edit_message_text.call_args.kwargs["reply_markup"]
    assert "tap a set" in text
    assert any("60" in label for label in button_labels(markup))
    assert "✏️ Rename exercise" in button_labels(markup)


def test_choosing_a_set_shows_its_actions(context, bench):
    enter_sets_view(context, bench)
    set_id = context.bot_data["db"].list_logged_sets(USER_ID, bench.id)[0].id
    update = button_update(f"hs:{set_id}")
    assert run(history.set_chosen(update, context)) == history.SET_ACTIONS
    markup = update.callback_query.edit_message_text.call_args.kwargs["reply_markup"]
    assert "✏️ Edit" in button_labels(markup)


def test_editing_a_set_updates_it(context, bench):
    enter_sets_view(context, bench)
    set_id = context.bot_data["db"].list_logged_sets(USER_ID, bench.id)[0].id
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    run(history.edit_set_pressed(button_update("h:editset"), context))
    update = message_update("65 8")
    assert run(history.edit_set_received(update, context)) == history.VIEWING_SETS
    assert context.bot_data["db"].get_set(USER_ID, set_id).as_entry() == SetEntry(65, 8)
    assert "Updated" in update.message.reply_text.call_args.args[0]


def test_editing_a_set_updates_its_notion_page(context, bench):
    db = context.bot_data["db"]
    set_id = db.list_logged_sets(USER_ID, bench.id)[0].id
    db.set_notion_page_id(USER_ID, set_id, "page-1")
    notion = SimpleNamespace(
        update_set=AsyncMock(), create_set=AsyncMock(return_value="page-2")
    )
    context.bot_data["notion"] = notion

    enter_sets_view(context, bench)
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    run(history.edit_set_pressed(button_update("h:editset"), context))
    run(history.edit_set_received(message_update("65 8"), context))

    notion.update_set.assert_awaited_once()
    assert notion.update_set.call_args.args[0] == "page-1"
    notion.create_set.assert_not_called()


def test_editing_a_set_without_a_notion_page_creates_one(context, bench):
    db = context.bot_data["db"]
    set_id = db.list_logged_sets(USER_ID, bench.id)[0].id
    notion = SimpleNamespace(
        update_set=AsyncMock(), create_set=AsyncMock(return_value="page-2")
    )
    context.bot_data["notion"] = notion

    enter_sets_view(context, bench)
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    run(history.edit_set_pressed(button_update("h:editset"), context))
    run(history.edit_set_received(message_update("65 8"), context))

    notion.create_set.assert_awaited_once()
    assert db.get_set(USER_ID, set_id).notion_page_id == "page-2"


def test_editing_a_set_rejects_bad_input(context, bench):
    enter_sets_view(context, bench)
    set_id = context.bot_data["db"].list_logged_sets(USER_ID, bench.id)[0].id
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    run(history.edit_set_pressed(button_update("h:editset"), context))
    update = message_update("oops")
    assert run(history.edit_set_received(update, context)) == history.EDITING_SET
    assert context.bot_data["db"].get_set(USER_ID, set_id).as_entry() == SetEntry(60, 10)


def test_deleting_a_set_requires_confirmation(context, bench):
    enter_sets_view(context, bench)
    set_id = context.bot_data["db"].list_logged_sets(USER_ID, bench.id)[0].id
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    assert run(history.delete_set_pressed(button_update("h:delset"), context)) == (
        history.CONFIRMING_DELETE_SET
    )
    assert context.bot_data["db"].get_set(USER_ID, set_id) is not None

    assert run(history.delete_set_confirmed(button_update("h:delset:yes"), context)) == (
        history.VIEWING_SETS
    )
    assert context.bot_data["db"].get_set(USER_ID, set_id) is None


def test_deleting_a_set_archives_its_notion_page(context, bench):
    db = context.bot_data["db"]
    set_id = db.list_logged_sets(USER_ID, bench.id)[0].id
    db.set_notion_page_id(USER_ID, set_id, "page-1")
    notion = SimpleNamespace(archive_page=AsyncMock())
    context.bot_data["notion"] = notion

    enter_sets_view(context, bench)
    run(history.set_chosen(button_update(f"hs:{set_id}"), context))
    run(history.delete_set_confirmed(button_update("h:delset:yes"), context))

    notion.archive_page.assert_awaited_once_with("page-1")


def test_deleting_an_exercise_archives_all_its_notion_pages(context, bench):
    db = context.bot_data["db"]
    set_id = db.list_logged_sets(USER_ID, bench.id)[0].id
    db.set_notion_page_id(USER_ID, set_id, "page-1")
    notion = SimpleNamespace(archive_page=AsyncMock())
    context.bot_data["notion"] = notion

    enter_sets_view(context, bench)
    run(history.delete_exercise_confirmed(button_update("h:delex:yes"), context))

    notion.archive_page.assert_awaited_once_with("page-1")


def test_renaming_exercise(context, bench):
    enter_sets_view(context, bench)
    run(history.rename_pressed(button_update("h:rename"), context))
    update = message_update("Incline Bench Press")
    assert run(history.rename_received(update, context)) == history.VIEWING_SETS
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).name == "Incline Bench Press"
    assert context.user_data["exercise_name"] == "Incline Bench Press"


def test_renaming_exercise_rejects_duplicate(context, bench):
    context.bot_data["db"].add_exercise(USER_ID, "Chest", "Incline Press")
    enter_sets_view(context, bench)
    run(history.rename_pressed(button_update("h:rename"), context))
    update = message_update("incline press")
    assert run(history.rename_received(update, context)) == history.RENAMING_EXERCISE
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).name == "Bench Press"


def test_deleting_exercise_requires_confirmation_then_removes_it(context, bench):
    enter_sets_view(context, bench)
    assert run(
        history.delete_exercise_pressed(button_update("h:delex"), context)
    ) == history.CONFIRMING_DELETE_EXERCISE
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id) is not None

    update = button_update("h:delex:yes")
    assert run(history.delete_exercise_confirmed(update, context)) == history.CHOOSING_EXERCISE
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id) is None


def test_back_buttons_return_to_the_right_step(context, bench):
    enter_sets_view(context, bench)
    assert run(history.back_to_exercises(button_update("hb:exercises"), context)) == (
        history.CHOOSING_EXERCISE
    )
    assert run(history.back_to_groups(button_update("hb:groups"), context)) == (
        history.CHOOSING_GROUP
    )


def test_stop_clears_state(context, bench):
    enter_sets_view(context, bench)
    update = button_update("h:stop")
    assert run(history.stop(update, context)) == history.ConversationHandler.END
    assert context.user_data == {}


def test_info_screen_shows_no_note_or_photo_by_default(context, bench):
    enter_sets_view(context, bench)
    update = button_update("h:info")
    assert run(history.info_pressed(update, context)) == history.EXERCISE_INFO
    text = update.callback_query.edit_message_text.call_args.args[0]
    assert "No note set." in text
    assert "No photo saved." in text


def test_setting_a_note_shows_up_on_the_info_screen(context, bench):
    enter_sets_view(context, bench)
    run(history.info_pressed(button_update("h:info"), context))
    run(history.edit_note_pressed(button_update("h:editnote"), context))
    update = message_update("Cable station 2")
    assert run(history.note_received(update, context)) == history.EXERCISE_INFO
    text = update.message.reply_text.call_args.args[0]
    assert "Cable station 2" in text
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).note == "Cable station 2"


def test_clearing_a_note(context, bench):
    context.bot_data["db"].set_exercise_note(USER_ID, bench.id, "Cable station 2")
    enter_sets_view(context, bench)
    update = button_update("h:clearnote")
    assert run(history.clear_note_pressed(update, context)) == history.EXERCISE_INFO
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).note is None


def test_setting_a_photo(context, bench):
    enter_sets_view(context, bench)
    run(history.edit_photo_pressed(button_update("h:editphoto"), context))
    photo = SimpleNamespace(file_id="big_photo_id")
    update = SimpleNamespace(
        message=SimpleNamespace(photo=[photo], reply_text=AsyncMock()),
        callback_query=None,
        effective_user=SimpleNamespace(id=USER_ID),
    )
    assert run(history.photo_received(update, context)) == history.EXERCISE_INFO
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).photo_file_id == "big_photo_id"


def test_clearing_a_photo(context, bench):
    context.bot_data["db"].set_exercise_photo(USER_ID, bench.id, "big_photo_id")
    enter_sets_view(context, bench)
    update = button_update("h:clearphoto")
    assert run(history.clear_photo_pressed(update, context)) == history.EXERCISE_INFO
    assert context.bot_data["db"].get_exercise(USER_ID, bench.id).photo_file_id is None


def test_choosing_exercise_with_a_photo_sends_it(context, bench):
    context.bot_data["db"].set_exercise_photo(USER_ID, bench.id, "big_photo_id")
    run(history.group_chosen(button_update("hg:Chest"), context))
    update = button_update(f"he:{bench.id}")
    assert run(history.exercise_chosen(update, context)) == history.VIEWING_SETS
    context.bot.send_photo.assert_awaited_once_with(chat_id=123, photo="big_photo_id")


def test_exercise_list_shows_photo_marker(context, bench):
    context.bot_data["db"].set_exercise_photo(USER_ID, bench.id, "big_photo_id")
    update = button_update("hg:Chest")
    assert run(history.group_chosen(update, context)) == history.CHOOSING_EXERCISE
    markup = update.callback_query.edit_message_text.call_args.kwargs["reply_markup"]
    assert "📷 Bench Press" in button_labels(markup)
