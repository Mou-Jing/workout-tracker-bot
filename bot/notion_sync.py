"""Mirrors logged sets into a Notion database, if the user has set one up.

Every method is best-effort: if Notion is unreachable or returns an error,
we log it and move on, since Notion sync should never block logging a set
in Telegram.
"""

import logging

import httpx

from bot.db import Exercise, LoggedSet

logger = logging.getLogger(__name__)

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


class NotionSync:
    """Talks to the Notion API for one user's workout database."""

    def __init__(self, token: str, database_id: str):
        self._database_id = database_id
        self._client = httpx.AsyncClient(
            base_url=NOTION_API_BASE,
            headers={
                "Authorization": f"Bearer {token}",
                "Notion-Version": NOTION_VERSION,
                "Content-Type": "application/json",
            },
            timeout=10.0,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def _properties(self, exercise: Exercise, logged_set: LoggedSet) -> dict:
        date = logged_set.logged_at.replace(" ", "T") + "Z"
        properties = {
            "Exercise": {"title": [{"text": {"content": exercise.name}}]},
            "Muscle Group": {"select": {"name": exercise.muscle_group}},
            "Weight (kg)": {"number": logged_set.weight},
            "Reps": {"number": logged_set.reps},
            "Date": {"date": {"start": date}},
        }
        if exercise.note:
            properties["Note"] = {"rich_text": [{"text": {"content": exercise.note}}]}
        return properties

    async def create_set(self, exercise: Exercise, logged_set: LoggedSet) -> str | None:
        """Creates a Notion page for a newly logged set. Returns its page id, or None on failure."""
        try:
            response = await self._client.post(
                "/pages",
                json={
                    "parent": {"database_id": self._database_id},
                    "properties": self._properties(exercise, logged_set),
                },
            )
            response.raise_for_status()
            return response.json()["id"]
        except httpx.HTTPError:
            logger.exception("Failed to create Notion page for set %s", logged_set.id)
            return None

    async def update_set(
        self, page_id: str, exercise: Exercise, logged_set: LoggedSet
    ) -> None:
        try:
            response = await self._client.patch(
                f"/pages/{page_id}",
                json={"properties": self._properties(exercise, logged_set)},
            )
            response.raise_for_status()
        except httpx.HTTPError:
            logger.exception("Failed to update Notion page %s", page_id)

    async def archive_page(self, page_id: str) -> None:
        try:
            response = await self._client.patch(f"/pages/{page_id}", json={"archived": True})
            response.raise_for_status()
        except httpx.HTTPError:
            logger.exception("Failed to archive Notion page %s", page_id)
