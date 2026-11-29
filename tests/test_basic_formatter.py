import pytest

from flow.text.basic import format_basic

# Table-driven: (input, expected) with both optional features off
# (their own tests below cover remove_fillers/spoken_punctuation).
CASES = [
    ("", ""),
    ("   ", ""),
    ("hello world", "Hello world."),
    ("hello    world", "Hello world."),
    ("  hello world  ", "Hello world."),
    ("hello world.", "Hello world."),
    ("hello world!", "Hello world!"),
    ("hello world?", "Hello world?"),
    ("the the cat sat", "The cat sat."),
    ("The THE cat", "The cat."),
    ("five 5 5 5 counted", "Five 5 5 5 counted."),  # digit repeats kept
    ("check my_file.py please", "Check my_file.py please."),
    ("open config.toml now", "Open config.toml now."),
    ("run with --verbose flag", "Run with --verbose flag."),
    ("call myVariable here", "Call myVariable here."),
    (
        "visit https://Example.com/Path today",
        "Visit https://Example.com/Path today.",
    ),
    ("see code `foo  bar` now", "See code `foo  bar` now."),
    (
        "నమస్కారం ఎలా ఉన్నారు",
        "నమస్కారం ఎలా ఉన్నారు.",
    ),
]


@pytest.mark.parametrize("text, expected", CASES)
def test_format_basic(text, expected):
    assert format_basic(text) == expected


def test_frozen_span_repeat_is_not_collapsed():
    """Repeats of a frozen (code/URL) token are left alone - only plain
    word repeats get collapsed."""
    result = format_basic("open my_file.py my_file.py now")

    assert result == "Open my_file.py my_file.py now."


def test_filler_removal_off_by_default():
    assert format_basic("um I think uh so") == "Um I think uh so."


def test_filler_removal_when_enabled():
    result = format_basic("um I think uh so", remove_fillers=True)

    assert result == "I think so."


def test_spoken_punctuation_off_by_default():
    result = format_basic("hello comma world")

    assert result == "Hello comma world."


def test_spoken_punctuation_when_enabled():
    result = format_basic("hello comma world full stop", spoken_punctuation=True)

    assert result == "Hello, world."


def test_spoken_punctuation_new_line_has_no_trailing_space():
    result = format_basic("hello new line world", spoken_punctuation=True)

    assert result == "Hello\nworld."
