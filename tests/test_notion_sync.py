import asyncio
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from bot.db import Database
from bot.notion_sync import NotionSync
from bot.parsing import SetEntry


@pytest.fixture
def db():
    database = Database(":memory:")
    yield database
    database.close()


@pytest.fixture
def notion():
    sync = NotionSync("secret-token", "database-id")
    yield sync
    asyncio.run(sync.aclose())


def _response(status_code: int, json_body: dict) -> httpx.Response:
    request = httpx.Request("POST", "https://api.notion.com/v1/pages")
    return httpx.Response(status_code, json=json_body, request=request)


def test_create_set_posts_properties_and_returns_page_id(db, notion):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    [logged_set] = db.add_sets(1, exercise.id, [SetEntry(60, 10)])

    with patch.object(
        notion._client, "post", new=AsyncMock(return_value=_response(200, {"id": "page-1"}))
    ) as post:
        page_id = asyncio.run(notion.create_set(exercise, logged_set))

    assert page_id == "page-1"
    body = post.call_args.kwargs["json"]
    assert body["parent"] == {"database_id": "database-id"}
    properties = body["properties"]
    assert properties["Exercise"]["title"][0]["text"]["content"] == "Bench Press"
    assert properties["Muscle Group"]["select"]["name"] == "Chest"
    assert properties["Weight (kg)"]["number"] == 60
    assert properties["Reps"]["number"] == 10


def test_create_set_includes_the_exercise_note_when_set(db, notion):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    exercise = db.set_exercise_note(1, exercise.id, "Cable station 2")
    [logged_set] = db.add_sets(1, exercise.id, [SetEntry(60, 10)])

    with patch.object(
        notion._client, "post", new=AsyncMock(return_value=_response(200, {"id": "page-1"}))
    ) as post:
        asyncio.run(notion.create_set(exercise, logged_set))

    note = post.call_args.kwargs["json"]["properties"]["Note"]
    assert note["rich_text"][0]["text"]["content"] == "Cable station 2"


def test_create_set_returns_none_on_http_error(db, notion):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    [logged_set] = db.add_sets(1, exercise.id, [SetEntry(60, 10)])

    with patch.object(
        notion._client, "post", new=AsyncMock(return_value=_response(400, {"message": "bad"}))
    ):
        page_id = asyncio.run(notion.create_set(exercise, logged_set))

    assert page_id is None


def test_update_set_patches_the_existing_page(db, notion):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    [logged_set] = db.add_sets(1, exercise.id, [SetEntry(60, 10)])

    with patch.object(
        notion._client, "patch", new=AsyncMock(return_value=_response(200, {"id": "page-1"}))
    ) as patch_call:
        asyncio.run(notion.update_set("page-1", exercise, logged_set))

    assert patch_call.call_args.args[0] == "/pages/page-1"


def test_archive_page_sends_archived_true(notion):
    with patch.object(
        notion._client, "patch", new=AsyncMock(return_value=_response(200, {"id": "page-1"}))
    ) as patch_call:
        asyncio.run(notion.archive_page("page-1"))

    assert patch_call.call_args.kwargs["json"] == {"archived": True}
