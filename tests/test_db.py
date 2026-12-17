import sqlite3

import pytest

from bot.db import Database
from bot.parsing import SetEntry


@pytest.fixture
def db():
    database = Database(":memory:")  # a fresh, throwaway database per test
    yield database
    database.close()


def test_add_and_list_exercises_sorted(db):
    db.add_exercise(1, "Chest", "Incline DB Press")
    db.add_exercise(1, "Chest", "Bench Press")
    names = [e.name for e in db.list_exercises(1, "Chest")]
    assert names == ["Bench Press", "Incline DB Press"]


def test_exercises_are_private_to_each_user(db):
    db.add_exercise(1, "Chest", "Bench Press")
    assert db.list_exercises(2, "Chest") == []


def test_exercises_are_separate_per_muscle_group(db):
    db.add_exercise(1, "Legs", "Squat")
    assert db.list_exercises(1, "Chest") == []


def test_duplicate_name_is_rejected_ignoring_case(db):
    db.add_exercise(1, "Chest", "Bench Press")
    with pytest.raises(ValueError, match="already have"):
        db.add_exercise(1, "Chest", "bench press")


def test_name_is_cleaned_up(db):
    exercise = db.add_exercise(1, "Chest", "  Bench    Press ")
    assert exercise.name == "Bench Press"


@pytest.mark.parametrize("bad_name", ["", "   ", "x" * 41])
def test_invalid_names_are_rejected(db, bad_name):
    with pytest.raises(ValueError):
        db.add_exercise(1, "Chest", bad_name)


def test_unknown_muscle_group_is_rejected(db):
    with pytest.raises(ValueError):
        db.add_exercise(1, "Neck", "Shrugs")


def test_get_exercise_checks_owner(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    assert db.get_exercise(1, exercise.id) == exercise
    assert db.get_exercise(2, exercise.id) is None


def test_add_and_list_sets(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])
    db.add_sets(1, exercise.id, [SetEntry(65, 6)])
    assert db.list_sets(1, exercise.id) == [
        SetEntry(60, 10),
        SetEntry(62.5, 8),
        SetEntry(65, 6),
    ]


def test_cannot_log_sets_to_another_users_exercise(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    with pytest.raises(ValueError):
        db.add_sets(2, exercise.id, [SetEntry(60, 10)])
    assert db.list_sets(1, exercise.id) == []


def test_rename_exercise(db):
    exercise = db.add_exercise(1, "Chest", "Bench")
    renamed = db.rename_exercise(1, exercise.id, "Bench Press")
    assert renamed.name == "Bench Press"
    assert db.get_exercise(1, exercise.id).name == "Bench Press"


def test_rename_exercise_rejects_duplicate(db):
    db.add_exercise(1, "Chest", "Bench Press")
    exercise = db.add_exercise(1, "Chest", "Incline Press")
    with pytest.raises(ValueError, match="already have"):
        db.rename_exercise(1, exercise.id, "bench press")


def test_rename_unknown_exercise_raises(db):
    with pytest.raises(ValueError):
        db.rename_exercise(1, 999, "New Name")


def test_delete_exercise_removes_its_sets(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10)])
    db.delete_exercise(1, exercise.id)
    assert db.get_exercise(1, exercise.id) is None
    assert db.list_sets(1, exercise.id) == []


def test_delete_exercise_is_scoped_to_owner(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.delete_exercise(2, exercise.id)  # wrong user, should do nothing
    assert db.get_exercise(1, exercise.id) is not None


def test_list_logged_sets_and_get_set(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])
    logged = db.list_logged_sets(1, exercise.id)
    assert [s.as_entry() for s in logged] == [SetEntry(60, 10), SetEntry(62.5, 8)]
    assert db.get_set(1, logged[0].id) == logged[0]
    assert db.get_set(2, logged[0].id) is None  # wrong user


def test_update_set(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10)])
    set_id = db.list_logged_sets(1, exercise.id)[0].id
    db.update_set(1, set_id, SetEntry(65, 8))
    assert db.get_set(1, set_id).as_entry() == SetEntry(65, 8)


def test_update_unknown_set_raises(db):
    with pytest.raises(ValueError):
        db.update_set(1, 999, SetEntry(60, 10))


def test_delete_set(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])
    set_id = db.list_logged_sets(1, exercise.id)[0].id
    db.delete_set(1, set_id)
    assert [s.as_entry() for s in db.list_logged_sets(1, exercise.id)] == [SetEntry(62.5, 8)]


def test_set_and_clear_exercise_note(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    updated = db.set_exercise_note(1, exercise.id, "  Cable station 2  ")
    assert updated.note == "Cable station 2"
    assert db.get_exercise(1, exercise.id).note == "Cable station 2"

    cleared = db.set_exercise_note(1, exercise.id, None)
    assert cleared.note is None


def test_set_exercise_note_rejects_too_long(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    with pytest.raises(ValueError, match="under"):
        db.set_exercise_note(1, exercise.id, "x" * 201)


def test_set_exercise_note_unknown_exercise_raises(db):
    with pytest.raises(ValueError):
        db.set_exercise_note(1, 999, "note")


def test_set_and_clear_exercise_photo(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    updated = db.set_exercise_photo(1, exercise.id, "AgAD_fake_file_id")
    assert updated.photo_file_id == "AgAD_fake_file_id"
    cleared = db.set_exercise_photo(1, exercise.id, None)
    assert cleared.photo_file_id is None


def test_export_rows_joins_exercise_and_sets(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.set_exercise_note(1, exercise.id, "Station 2")
    db.add_sets(1, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])
    rows = db.export_rows(1)
    assert [dict(r) for r in rows] == [
        {
            "muscle_group": "Chest",
            "exercise": "Bench Press",
            "note": "Station 2",
            "weight": 60,
            "reps": 10,
            "logged_at": rows[0]["logged_at"],
        },
        {
            "muscle_group": "Chest",
            "exercise": "Bench Press",
            "note": "Station 2",
            "weight": 62.5,
            "reps": 8,
            "logged_at": rows[1]["logged_at"],
        },
    ]


def test_export_rows_is_scoped_to_user(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    db.add_sets(1, exercise.id, [SetEntry(60, 10)])
    assert db.export_rows(2) == []


def test_add_sets_returns_the_new_sets_in_order(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    new_sets = db.add_sets(1, exercise.id, [SetEntry(60, 10), SetEntry(62.5, 8)])
    assert [s.as_entry() for s in new_sets] == [SetEntry(60, 10), SetEntry(62.5, 8)]
    assert all(s.notion_page_id is None for s in new_sets)


def test_set_notion_page_id_records_and_clears_it(db):
    exercise = db.add_exercise(1, "Chest", "Bench Press")
    [new_set] = db.add_sets(1, exercise.id, [SetEntry(60, 10)])
    db.set_notion_page_id(1, new_set.id, "page-123")
    assert db.get_set(1, new_set.id).notion_page_id == "page-123"
    db.set_notion_page_id(1, new_set.id, None)
    assert db.get_set(1, new_set.id).notion_page_id is None


def test_migration_adds_notion_page_id_column_to_an_older_database(tmp_path):
    path = str(tmp_path / "old.db")
    old_conn = sqlite3.connect(path)
    old_conn.executescript(
        """
        CREATE TABLE exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            muscle_group TEXT NOT NULL,
            name TEXT NOT NULL COLLATE NOCASE,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE (user_id, muscle_group, name)
        );
        CREATE TABLE sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            exercise_id INTEGER NOT NULL REFERENCES exercises (id) ON DELETE CASCADE,
            weight REAL NOT NULL,
            reps INTEGER NOT NULL,
            logged_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    old_conn.execute(
        "INSERT INTO exercises (user_id, muscle_group, name) VALUES (1, 'Chest', 'Bench Press')"
    )
    old_conn.execute(
        "INSERT INTO sets (user_id, exercise_id, weight, reps) VALUES (1, 1, 60, 10)"
    )
    old_conn.commit()
    old_conn.close()

    db = Database(path)
    [logged_set] = db.list_logged_sets(1, 1)
    assert logged_set.weight == 60
    assert logged_set.notion_page_id is None


def test_migration_adds_note_and_photo_columns_to_an_older_database(tmp_path):
    path = str(tmp_path / "old.db")
    old_conn = sqlite3.connect(path)
    old_conn.executescript(
        """
        CREATE TABLE exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            muscle_group TEXT NOT NULL,
            name TEXT NOT NULL COLLATE NOCASE,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE (user_id, muscle_group, name)
        );
        """
    )
    old_conn.execute(
        "INSERT INTO exercises (user_id, muscle_group, name) VALUES (1, 'Chest', 'Bench Press')"
    )
    old_conn.commit()
    old_conn.close()

    db = Database(path)
    exercise = db.list_exercises(1, "Chest")[0]
    assert exercise.name == "Bench Press"
    assert exercise.note is None
    assert exercise.photo_file_id is None
    db.close()
