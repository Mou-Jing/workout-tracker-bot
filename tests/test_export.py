import asyncio
import csv
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.db import Database
from bot.export import export_command
from bot.parsing import SetEntry

USER_ID = 42


@pytest.fixture
def context():
    db = Database(":memory:")
    yield SimpleNamespace(bot_data={"db": db})
    db.close()


def message_update():
    message = SimpleNamespace(reply_text=AsyncMock(), reply_document=AsyncMock())
    return SimpleNamespace(message=message, effective_user=SimpleNamespace(id=USER_ID))


def run(coro):
    return asyncio.run(coro)


def test_export_with_no_logged_sets_sends_a_message_not_a_file(context):
    update = message_update()
    run(export_command(update, context))
    update.message.reply_text.assert_awaited_once()
    update.message.reply_document.assert_not_called()


def test_export_sends_a_csv_with_every_logged_set(context):
    db = context.bot_data["db"]
    exercise = db.add_exercise(USER_ID, "Chest", "Bench Press")
    db.add_sets(USER_ID, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])

    update = message_update()
    run(export_command(update, context))

    update.message.reply_document.assert_awaited_once()
    kwargs = update.message.reply_document.call_args.kwargs
    assert kwargs["document"].filename == "workouts.csv"
    csv_bytes = kwargs["document"].input_file_content
    rows = list(csv.reader(io.StringIO(csv_bytes.decode("utf-8"))))
    assert rows[0] == ["muscle_group", "exercise", "weight_kg", "reps", "logged_at_utc"]
    assert rows[1][:4] == ["Chest", "Bench Press", "60", "10"]
    assert rows[2][:4] == ["Chest", "Bench Press", "62.5", "8"]
    assert "2 logged sets" in update.message.reply_document.call_args.kwargs["caption"]
