"""Turns what the user types (like "60 10") into weight and reps.

Kept separate from the Telegram code so it is easy to test on its own.
"""

import re
from dataclasses import dataclass

MAX_WEIGHT = 1000
MAX_REPS = 500
MAX_SETS_PER_MESSAGE = 30

# Accepts "60 10", "60x10", "60 x 10", "60kg x 10", "62.5 6", "60*10", "60 10 reps"
SET_PATTERN = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(?:kg)?\s*(?:[x×*]\s*|\s+)(\d+)\s*(?:reps?)?\s*$",
    re.IGNORECASE,
)

FORMAT_HELP = "Use weight then reps, like 60 10 (60 kg for 10 reps). For bodyweight, use 0."


@dataclass(frozen=True)
class SetEntry:
    weight: float
    reps: int

    def __str__(self) -> str:
        return f"{format_weight(self.weight)} kg × {self.reps}"


def format_weight(weight: float) -> str:
    """60.0 -> "60", 62.5 -> "62.5"."""
    return f"{weight:g}"


def parse_set(text: str) -> SetEntry:
    """Parses one set. Raises ValueError with a friendly message if invalid."""
    match = SET_PATTERN.match(text)
    if not match:
        raise ValueError(f"I couldn't read \"{text.strip()}\". {FORMAT_HELP}")
    weight, reps = float(match.group(1)), int(match.group(2))
    if weight > MAX_WEIGHT:
        raise ValueError(f"{format_weight(weight)} kg looks too heavy. Is that a typo?")
    if not 1 <= reps <= MAX_REPS:
        raise ValueError(f"Reps must be between 1 and {MAX_REPS}.")
    return SetEntry(weight, reps)


def parse_sets(text: str) -> list[SetEntry]:
    """Parses several sets, one per line (commas also work as separators)."""
    lines = [line for line in re.split(r"[\n,;]", text) if line.strip()]
    if not lines:
        raise ValueError(f"I didn't find any sets. {FORMAT_HELP}")
    if len(lines) > MAX_SETS_PER_MESSAGE:
        raise ValueError(f"Please send at most {MAX_SETS_PER_MESSAGE} sets at a time.")
    entries = []
    for number, line in enumerate(lines, start=1):
        try:
            entries.append(parse_set(line))
        except ValueError as error:
            raise ValueError(f"Set {number}: {error}") from None
    return entries
