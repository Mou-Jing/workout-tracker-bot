from bot.db import Exercise
from bot.exercise_display import exercise_label


def make_exercise(**overrides):
    defaults = {"id": 1, "user_id": 1, "muscle_group": "Chest", "name": "Bench Press"}
    return Exercise(**{**defaults, **overrides})


def test_label_has_no_marker_by_default():
    assert exercise_label(make_exercise()) == "Bench Press"


def test_label_shows_note_marker():
    assert exercise_label(make_exercise(note="Station 2")) == "📝 Bench Press"


def test_label_shows_photo_marker():
    assert exercise_label(make_exercise(photo_file_id="abc")) == "📷 Bench Press"


def test_photo_marker_wins_over_note_marker():
    assert exercise_label(make_exercise(note="x", photo_file_id="abc")) == "📷 Bench Press"
