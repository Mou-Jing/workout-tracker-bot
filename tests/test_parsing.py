import pytest

from bot.parsing import SetEntry, parse_set, parse_sets


@pytest.mark.parametrize(
    "text, expected",
    [
        ("60 10", SetEntry(60, 10)),
        ("60x10", SetEntry(60, 10)),
        ("60 x 10", SetEntry(60, 10)),
        ("60X10", SetEntry(60, 10)),
        ("60*10", SetEntry(60, 10)),
        ("60kg x 10", SetEntry(60, 10)),
        ("60 kg 10 reps", SetEntry(60, 10)),
        ("62.5 6", SetEntry(62.5, 6)),
        ("  0 12  ", SetEntry(0, 12)),
    ],
)
def test_parse_set_accepts_common_formats(text, expected):
    assert parse_set(text) == expected


@pytest.mark.parametrize("text", ["", "60", "abc", "60 ten", "10 60 5", "-5 10", "60 0"])
def test_parse_set_rejects_bad_input(text):
    with pytest.raises(ValueError):
        parse_set(text)


def test_parse_set_rejects_unrealistic_values():
    with pytest.raises(ValueError, match="too heavy"):
        parse_set("5000 1")
    with pytest.raises(ValueError, match="Reps"):
        parse_set("60 1000")


def test_parse_sets_one_per_line_skipping_blanks():
    assert parse_sets("60 10\n\n60 8\n62.5 6\n") == [
        SetEntry(60, 10),
        SetEntry(60, 8),
        SetEntry(62.5, 6),
    ]


def test_parse_sets_accepts_commas():
    assert parse_sets("60x10, 60x8") == [SetEntry(60, 10), SetEntry(60, 8)]


def test_parse_sets_says_which_line_is_wrong():
    with pytest.raises(ValueError, match="Set 2"):
        parse_sets("60 10\noops\n60 8")


def test_parse_sets_rejects_empty_and_too_many():
    with pytest.raises(ValueError):
        parse_sets("  \n ")
    with pytest.raises(ValueError, match="at most"):
        parse_sets("\n".join(["60 10"] * 31))


def test_set_entry_displays_nicely():
    assert str(SetEntry(60.0, 10)) == "60 kg × 10"
    assert str(SetEntry(62.5, 6)) == "62.5 kg × 6"
