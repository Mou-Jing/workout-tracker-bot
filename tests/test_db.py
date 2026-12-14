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
