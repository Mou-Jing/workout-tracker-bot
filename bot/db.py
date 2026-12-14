"""All database access lives here, so the rest of the bot never writes SQL.

Tables:
  exercises  - exercises each user has named, grouped by muscle group
"""

import sqlite3
from dataclasses import dataclass

MUSCLE_GROUPS = ["Chest", "Back", "Legs", "Shoulders", "Arms", "Core"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS exercises (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    muscle_group TEXT    NOT NULL,
    name         TEXT    NOT NULL COLLATE NOCASE,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, muscle_group, name)
);
"""

MAX_EXERCISE_NAME_LENGTH = 40


@dataclass(frozen=True)
class Exercise:
    id: int
    user_id: int
    muscle_group: str
    name: str


class Database:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---- exercises -------------------------------------------------------

    def add_exercise(self, user_id: int, muscle_group: str, name: str) -> Exercise:
        """Saves a new exercise. Raises ValueError if the name is invalid or taken."""
        name = " ".join(name.split())  # trim and collapse extra spaces
        if muscle_group not in MUSCLE_GROUPS:
            raise ValueError(f"Unknown muscle group: {muscle_group}")
        if not name:
            raise ValueError("The exercise name can't be empty.")
        if len(name) > MAX_EXERCISE_NAME_LENGTH:
            raise ValueError(
                f"Please keep the name under {MAX_EXERCISE_NAME_LENGTH} characters."
            )
        try:
            cur = self.conn.execute(
                "INSERT INTO exercises (user_id, muscle_group, name) VALUES (?, ?, ?)",
                (user_id, muscle_group, name),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"You already have '{name}' under {muscle_group}.")
        self.conn.commit()
        return Exercise(cur.lastrowid, user_id, muscle_group, name)

    def list_exercises(self, user_id: int, muscle_group: str) -> list[Exercise]:
        rows = self.conn.execute(
            "SELECT id, user_id, muscle_group, name FROM exercises "
            "WHERE user_id = ? AND muscle_group = ? ORDER BY name",
            (user_id, muscle_group),
        ).fetchall()
        return [Exercise(**dict(row)) for row in rows]

    def get_exercise(self, user_id: int, exercise_id: int) -> Exercise | None:
        """Returns the exercise only if it belongs to this user."""
        row = self.conn.execute(
            "SELECT id, user_id, muscle_group, name FROM exercises "
            "WHERE id = ? AND user_id = ?",
            (exercise_id, user_id),
        ).fetchone()
        return Exercise(**dict(row)) if row else None
