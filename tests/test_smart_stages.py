"""Smart-mode stages: positive, negative and ambiguous examples for each."""

import pytest

from flow.text.engine import TextEngine
from flow.text.guard import check
from flow.text.model import Context, Edit

SMART = TextEngine(mode="smart", spoken_punctuation=True)


def smart(text):
    result = SMART.process(text)
    assert not result.rejected, [(s.name, s.reason) for s in result.rejected]
    return result.final


def _cases(*rows):
    return pytest.mark.parametrize("text, expected", rows)


# ---- explicit corrections ------------------------------------------------------

@_cases(
    ("meet on Monday actually Tuesday", "Meet on Tuesday."),
    ("let's say friday sorry saturday", "Let's say saturday."),
    ("due on March 3 I mean March 4", "Due on March 4."),
    ("on the 5th actually the 6th", "On the 6th."),
    ("in May actually June", "In June."),
    ("at 3 pm I mean 4 pm", "At 4 pm."),
    ("at 3:30 actually 4:15", "At 4:15."),
    ("send it to John I mean Mary", "Send it to Mary."),
    ("ask Anna Smith or rather Anna Jones", "Ask Anna Jones."),
)
def test_explicit_corrections(text, expected):
    assert smart(text) == expected


@_cases(
    ("I may actually go", "I may actually go."),                       # month word as a verb
    ("Monday was actually fine", "Monday was actually fine."),          # no second weekday
    ("tell John sorry Mary is late", "Tell John sorry Mary is late."),  # "sorry" between names is ordinary
    ("John actually Mary said hi", "John actually Mary said hi."),      # names need "I mean"/"or rather"
    ("I mean it", "I mean it."),
    ("Monday I mean it", "Monday I mean it."),
    ("we can't do Monday actually Tuesday", "We can't do Tuesday."),   # negation outside the correction stays
)
def test_not_corrections(text, expected):
    assert smart(text) == expected


# ---- scratch that ------------------------------------------------------------------

@_cases(
    ("Meet Monday. Scratch that. Meet Tuesday.", "Meet Tuesday."),
    ("Send it to Bob, scratch that, send it to Ann.", "Send it to Ann."),
    ("Hello there. Call me at 5, scratch that.", "Hello there."),
)
def test_scratch_that(text, expected):
    assert smart(text) == expected


@_cases(
    ("don't scratch that", "Don't scratch that."),
    ("I need to scratch that itch", "I need to scratch that itch."),
    ("Scratch that.", "Scratch that."),                      # nothing before it
    ("the cat will scratch that, then sleep", "The cat will scratch that, then sleep."),
)
def test_scratch_that_in_ordinary_speech(text, expected):
    assert smart(text) == expected


# ---- false starts ------------------------------------------------------------------

@_cases(
    ("I think we I think we should go", "I think we should go."),
    ("can you can you send it", "Can you send it."),
    ("we should, we should go", "We should, we should go."),  # with a pause mark: leave it
)
def test_false_starts(text, expected):
    assert smart(text) == expected


@_cases(
    ("not now not now", "Not now not now."),      # negations kept
    ("one two one two", "One two one two."),      # numbers kept
    ("New York and New Jersey", "New York and New Jersey."),
)
def test_repeated_phrases_that_are_meant(text, expected):
    assert smart(text) == expected


# ---- spoken punctuation and paragraphs ----------------------------------------------

@_cases(
    ("hello comma how are you question mark", "Hello, how are you?"),
    ("first point period new paragraph second point", "First point.\n\nSecond point."),
    ("note colon bring snacks", "Note: bring snacks."),
    ("wow exclamation point", "Wow!"),
)
def test_spoken_punctuation(text, expected):
    assert smart(text) == expected


@_cases(
    ("the comma is misplaced", "The comma is misplaced."),
    ("export a comma-separated list", "Export a comma-separated list."),
    ("it took a long period of time", "It took a long period of time."),
    ("a trial period", "A trial period."),
)
def test_punctuation_words_used_as_words(text, expected):
    assert smart(text) == expected


def test_spoken_punctuation_off_leaves_words():
    assert TextEngine(mode="smart").process("hello comma world").final == "Hello comma world."


# ---- lists ---------------------------------------------------------------------------

@_cases(
    ("my goals are, first, finish the report, second, call mom, third, buy milk",
     "My goals are:\n1. Finish the report\n2. Call mom\n3. Buy milk."),
    ("Steps. First, open the app. Second, sign in.", "Steps.\n1. Open the app\n2. Sign in."),
    ("number one eggs, number two bread", "1. Eggs\n2. Bread."),
    ("Shopping. Bullet point eggs. Bullet point bread.", "Shopping.\n- Eggs\n- Bread."),
)
def test_lists(text, expected):
    assert smart(text) == expected


@_cases(
    ("the first time I saw the second movie", "The first time I saw the second movie."),
    ("First of all, thanks. Second, nothing else.", "First of all, thanks. Second, nothing else."),
    ("First, we eat.", "First, we eat."),                              # one marker is not a list
    ("Second, we eat. Third, we sleep.", "Second, we eat. Third, we sleep."),  # does not start at first
    ("I have one dog and two cats", "I have one dog and two cats."),
)
def test_not_lists(text, expected):
    assert smart(text) == expected


def test_list_markers_inside_protected_spans_are_ignored():
    text = "see https://x.io/first, second, and ok"
    assert "https://x.io/first" in smart(text)


# ---- guard on the new rules -----------------------------------------------------------

CTX = Context()


def test_guard_rejects_a_fake_list_edit():
    text = "the first time"
    edit = Edit("list.marker", " first ", "\n1. ", 3)
    assert check(text, "the\n1. time", [edit], CTX)


def test_guard_rejects_a_fake_scratch_edit():
    text = "I never said that"
    assert check(text, "", [Edit("command.scratch_that", text, "", 0)], CTX)


def test_guard_rejects_a_false_start_edit_that_drops_different_words():
    edit = Edit("false_start.repeat", "we must we should", "we should", 0)
    assert check("we must we should go", "we should go", [edit], CTX)


# ---- settings and languages ----------------------------------------------------------

def test_each_smart_feature_can_be_switched_off():
    text = "my goals are, first, a, second, b. I think we I think we go at 2 actually 3"
    engine = TextEngine(mode="smart", self_corrections=False, false_starts=False, lists=False)
    assert engine.process(text).final == "My goals are, first, a, second, b. I think we I think we go at 2 actually 3."


def test_light_mode_never_runs_smart_stages():
    assert TextEngine(mode="light").process("at 2 actually 3").final == "At 2 actually 3."


@pytest.mark.parametrize("language", ["te", "hi", None, "auto"])
def test_english_rules_are_off_for_other_languages(language):
    engine = TextEngine(mode="smart", spoken_punctuation=True, language=language)
    assert engine.process("um at 2 actually 3 comma").final == "Um at 2 actually 3 comma."


def test_english_rules_skip_non_latin_text_even_when_set_to_english():
    assert smart("నమస్కారం um ఎలా ఉన్నారు") == "నమస్కారం um ఎలా ఉన్నారు."


def test_protect_terms_keeps_dictionary_words_from_smart_edits():
    engine = TextEngine(mode="smart", vocabulary=["Um Labs"], protect_terms=True)
    assert engine.process("we met Um Labs").final == "We met Um Labs."
    loose = TextEngine(mode="smart", vocabulary=["Um Labs"], protect_terms=False)
    assert loose.process("we met Um Labs").final == "We met Labs."


@_cases(
    ("the API at https://api.x.io/v2 is not 5 GB", "The API at https://api.x.io/v2 is not 5 GB."),
    ("run rm -rf ./build then git push --force", "Run rm -rf ./build then git push --force."),
    ("email bob@x.com about user_id and myVar", "Email bob@x.com about user_id and myVar."),
)
def test_protected_content_survives_smart_mode(text, expected):
    assert smart(text) == expected
