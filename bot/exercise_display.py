"""Small shared helpers for showing an exercise, used by /log and /history."""

from bot.db import Exercise


def exercise_label(exercise: Exercise) -> str:
    """An exercise's button text, with a marker if it has a photo or note.

    Helps tell apart machines with the same exercise name but a different
    weight profile (e.g. two different cable stations), without opening the
    exercise just to check.
    """
    if exercise.photo_file_id:
        marker = "📷 "
    elif exercise.note:
        marker = "📝 "
    else:
        marker = ""
    return f"{marker}{exercise.name}"
