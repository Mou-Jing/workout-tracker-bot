"""All database access lives here, so the rest of the bot never writes SQL.

Tables:
  exercises  - exercises each user has named, grouped by muscle group
  sets       - every logged set: which exercise, weight, reps, and when
"""

import sqlite3
from dataclasses import dataclass

from bot.parsing import SetEntry

MUSCLE_GROUPS = ["Chest", "Back", "Legs", "Shoulders", "Arms", "Core"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS exercises (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    muscle_group TEXT    NOT NULL,
    name         TEXT    NOT NULL COLLATE NOCASE,
    note         TEXT,
    photo_file_id TEXT,
    created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, muscle_group, name)
);

CREATE TABLE IF NOT EXISTS sets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL,
    exercise_id    INTEGER NOT NULL REFERENCES exercises (id) ON DELETE CASCADE,
    weight         REAL    NOT NULL,
    reps           INTEGER NOT NULL,
    logged_at      TEXT    NOT NULL DEFAULT (datetime('now')),  -- UTC
    notion_page_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_sets_user_exercise_time
    ON sets (user_id, exercise_id, logged_at);
"""

MAX_EXERCISE_NAME_LENGTH = 40
MAX_NOTE_LENGTH = 200

EXERCISE_COLUMNS = "id, user_id, muscle_group, name, note, photo_file_id"
SET_COLUMNS = "id, weight, reps, logged_at, notion_page_id"


@dataclass(frozen=True)
class Exercise:
    id: int
    user_id: int
    muscle_group: str
    name: str
    note: str | None = None
    photo_file_id: str | None = None


@dataclass(frozen=True)
class LoggedSet:
    id: int
    weight: float
    reps: int
    logged_at: str  # "YYYY-MM-DD HH:MM:SS", UTC
    notion_page_id: str | None = None

    def as_entry(self) -> SetEntry:
        return SetEntry(self.weight, self.reps)


class Database:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        """Adds columns introduced after a database file may already exist.

        `CREATE TABLE IF NOT EXISTS` only creates a table the first time, so
        a database file from an older version of the bot needs its existing
        `exercises` table updated by hand.
        """
        existing = {row["name"] for row in self.conn.execute("PRAGMA table_info(exercises)")}
        if "note" not in existing:
            self.conn.execute("ALTER TABLE exercises ADD COLUMN note TEXT")
        if "photo_file_id" not in existing:
            self.conn.execute("ALTER TABLE exercises ADD COLUMN photo_file_id TEXT")
        existing_sets = {row["name"] for row in self.conn.execute("PRAGMA table_info(sets)")}
        if "notion_page_id" not in existing_sets:
            self.conn.execute("ALTER TABLE sets ADD COLUMN notion_page_id TEXT")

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
            f"SELECT {EXERCISE_COLUMNS} FROM exercises "
            "WHERE user_id = ? AND muscle_group = ? ORDER BY name",
            (user_id, muscle_group),
        ).fetchall()
        return [Exercise(**dict(row)) for row in rows]

    def get_exercise(self, user_id: int, exercise_id: int) -> Exercise | None:
        """Returns the exercise only if it belongs to this user."""
        row = self.conn.execute(
            f"SELECT {EXERCISE_COLUMNS} FROM exercises WHERE id = ? AND user_id = ?",
            (exercise_id, user_id),
        ).fetchone()
        return Exercise(**dict(row)) if row else None

    def rename_exercise(self, user_id: int, exercise_id: int, new_name: str) -> Exercise:
        """Renames an exercise. Raises ValueError if invalid, taken, or not found."""
        exercise = self.get_exercise(user_id, exercise_id)
        if exercise is None:
            raise ValueError("That exercise doesn't exist.")
        new_name = " ".join(new_name.split())
        if not new_name:
            raise ValueError("The exercise name can't be empty.")
        if len(new_name) > MAX_EXERCISE_NAME_LENGTH:
            raise ValueError(
                f"Please keep the name under {MAX_EXERCISE_NAME_LENGTH} characters."
            )
        try:
            self.conn.execute(
                "UPDATE exercises SET name = ? WHERE id = ? AND user_id = ?",
                (new_name, exercise_id, user_id),
            )
        except sqlite3.IntegrityError:
            raise ValueError(f"You already have '{new_name}' under {exercise.muscle_group}.")
        self.conn.commit()
        return self.get_exercise(user_id, exercise.id)

    def set_exercise_note(self, user_id: int, exercise_id: int, note: str | None) -> Exercise:
        """Sets or clears an exercise's note. Pass None to clear it."""
        if self.get_exercise(user_id, exercise_id) is None:
            raise ValueError("That exercise doesn't exist.")
        if note is not None:
            note = " ".join(note.split())
            if len(note) > MAX_NOTE_LENGTH:
                raise ValueError(f"Please keep the note under {MAX_NOTE_LENGTH} characters.")
            note = note or None  # an empty note is the same as clearing it
        with self.conn:
            self.conn.execute(
                "UPDATE exercises SET note = ? WHERE id = ? AND user_id = ?",
                (note, exercise_id, user_id),
            )
        return self.get_exercise(user_id, exercise_id)

    def set_exercise_photo(
        self, user_id: int, exercise_id: int, photo_file_id: str | None
    ) -> Exercise:
        """Sets or clears an exercise's photo. Pass None to clear it."""
        if self.get_exercise(user_id, exercise_id) is None:
            raise ValueError("That exercise doesn't exist.")
        with self.conn:
            self.conn.execute(
                "UPDATE exercises SET photo_file_id = ? WHERE id = ? AND user_id = ?",
                (photo_file_id, exercise_id, user_id),
            )
        return self.get_exercise(user_id, exercise_id)

    def delete_exercise(self, user_id: int, exercise_id: int) -> None:
        """Deletes an exercise and every set logged under it."""
        with self.conn:
            self.conn.execute(
                "DELETE FROM exercises WHERE id = ? AND user_id = ?", (exercise_id, user_id)
            )

    # ---- sets ------------------------------------------------------------

    def add_sets(self, user_id: int, exercise_id: int, entries: list[SetEntry]) -> list[LoggedSet]:
        """Saves sets together: either all of them are saved or none are.

        Returns the newly created sets, in the order given, so callers can
        sync each one elsewhere (e.g. to Notion) right after saving it.
        """
        if self.get_exercise(user_id, exercise_id) is None:
            raise ValueError("That exercise doesn't exist.")
        with self.conn:  # one transaction
            ids = [
                self.conn.execute(
                    "INSERT INTO sets (user_id, exercise_id, weight, reps) VALUES (?, ?, ?, ?)",
                    (user_id, exercise_id, e.weight, e.reps),
                ).lastrowid
                for e in entries
            ]
        return [self.get_set(user_id, set_id) for set_id in ids]

    def list_sets(self, user_id: int, exercise_id: int) -> list[SetEntry]:
        """All sets for one exercise, oldest first."""
        rows = self.conn.execute(
            "SELECT weight, reps FROM sets WHERE user_id = ? AND exercise_id = ? "
            "ORDER BY logged_at, id",
            (user_id, exercise_id),
        ).fetchall()
        return [SetEntry(row["weight"], row["reps"]) for row in rows]

    def list_logged_sets(self, user_id: int, exercise_id: int) -> list[LoggedSet]:
        """Same as list_sets, but keeps each set's id and timestamp for editing."""
        rows = self.conn.execute(
            f"SELECT {SET_COLUMNS} FROM sets "
            "WHERE user_id = ? AND exercise_id = ? ORDER BY logged_at, id",
            (user_id, exercise_id),
        ).fetchall()
        return [LoggedSet(**dict(row)) for row in rows]

    def get_set(self, user_id: int, set_id: int) -> LoggedSet | None:
        """Returns the set only if it belongs to this user."""
        row = self.conn.execute(
            f"SELECT {SET_COLUMNS} FROM sets WHERE id = ? AND user_id = ?",
            (set_id, user_id),
        ).fetchone()
        return LoggedSet(**dict(row)) if row else None

    def set_notion_page_id(self, user_id: int, set_id: int, notion_page_id: str | None) -> None:
        """Records (or clears) the Notion page that mirrors this set."""
        with self.conn:
            self.conn.execute(
                "UPDATE sets SET notion_page_id = ? WHERE id = ? AND user_id = ?",
                (notion_page_id, set_id, user_id),
            )

    def update_set(self, user_id: int, set_id: int, entry: SetEntry) -> None:
        """Overwrites a set's weight and reps. Raises ValueError if not found."""
        if self.get_set(user_id, set_id) is None:
            raise ValueError("That set doesn't exist.")
        with self.conn:
            self.conn.execute(
                "UPDATE sets SET weight = ?, reps = ? WHERE id = ? AND user_id = ?",
                (entry.weight, entry.reps, set_id, user_id),
            )

    def delete_set(self, user_id: int, set_id: int) -> None:
        with self.conn:
            self.conn.execute(
                "DELETE FROM sets WHERE id = ? AND user_id = ?", (set_id, user_id)
            )

    def export_rows(self, user_id: int) -> list[sqlite3.Row]:
        """Every logged set, joined with its exercise, oldest first. For /export."""
        return self.conn.execute(
            "SELECT exercises.muscle_group AS muscle_group, exercises.name AS exercise, "
            "exercises.note AS note, sets.weight AS weight, sets.reps AS reps, "
            "sets.logged_at AS logged_at "
            "FROM sets JOIN exercises ON sets.exercise_id = exercises.id "
            "WHERE sets.user_id = ? ORDER BY sets.logged_at, sets.id",
            (user_id,),
        ).fetchall()
