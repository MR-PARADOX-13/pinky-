from flow.replacements import (
    load_replacements,
    apply_replacements,
    fuzzy_correct,
    DEFAULT_REPLACEMENTS,
)

VOCABULARY = ["Pinky", "Santosh", "RGUKT", "WhisperFlow", "Linux", "Ubuntu", "Ollama"]


def test_creates_default_file_when_missing(tmp_path):
    path = tmp_path / "pinky" / "replacements.txt"
    assert not path.exists()

    replacements = load_replacements(path)

    assert path.exists()
    assert replacements == DEFAULT_REPLACEMENTS


def test_loads_existing_file(tmp_path):
    path = tmp_path / "replacements.txt"
    path.write_text("viscoflow => WhisperFlow\nq => Pinky\n")

    replacements = load_replacements(path)

    assert replacements == {"viscoflow": "WhisperFlow", "q": "Pinky"}


def test_ignores_comments_and_malformed_lines(tmp_path):
    path = tmp_path / "replacements.txt"
    path.write_text("# comment\n\nfoo => bar\nno arrow here\n")

    replacements = load_replacements(path)

    assert replacements == {"foo": "bar"}


def test_apply_replacements_is_case_insensitive():
    text = "I am building Q as an alternative for Viscoflow."
    result = apply_replacements(text, {"viscoflow": "WhisperFlow", "q": "Pinky"})

    assert result == "I am building Pinky as an alternative for WhisperFlow."


def test_apply_replacements_is_whole_word_only():
    text = "Viscoflower is not Viscoflow"
    result = apply_replacements(text, {"viscoflow": "WhisperFlow"})

    assert result == "Viscoflower is not WhisperFlow"


def test_apply_replacements_whisperflow_variants():
    """Real hallucinations observed live: 'I am building you as an
    alternative for restore flow'/'booster flow' instead of WhisperFlow."""
    for variant in ["booster flow", "restore flow", "whisper flow", "vista flow"]:
        text = f"an alternative for {variant} in the Linux environment"
        result = apply_replacements(text, DEFAULT_REPLACEMENTS)
        assert result == "an alternative for WhisperFlow in the Linux environment"


def test_apply_replacements_longest_phrase_first():
    text = "rajivan the university"
    result = apply_replacements(
        text,
        {"rajivan": "WRONG", "rajivan the university": "Rajiv Gandhi University"},
    )

    assert result == "Rajiv Gandhi University"


def test_apply_replacements_handles_empty_input():
    assert apply_replacements("", {"a": "b"}) == ""
    assert apply_replacements("hello", {}) == "hello"
    assert apply_replacements(None, {"a": "b"}) is None


# fuzzy_correct: real mis-hearings observed across three separate live
# recordings of "Santosh", never logged in replacements.txt beforehand -
# this is exactly the case exact-match can't cover (see session notes:
# "Nantosh", "Sacentos", "Santhos" were three DIFFERENT wrong spellings).

def test_fuzzy_correct_catches_unseen_mishearing_nantosh():
    assert fuzzy_correct("I am Nantosh", VOCABULARY) == "I am Santosh"


def test_fuzzy_correct_catches_unseen_mishearing_sacentos():
    assert fuzzy_correct("I am Sacentos", VOCABULARY) == "I am Santosh"


def test_fuzzy_correct_catches_unseen_mishearing_santhos():
    assert fuzzy_correct("I am Santhos", VOCABULARY) == "I am Santosh"


def test_fuzzy_correct_leaves_already_correct_word_alone():
    assert fuzzy_correct("I am Santosh", VOCABULARY) == "I am Santosh"


def test_fuzzy_correct_does_not_touch_an_unrelated_real_word():
    """'Sai' (part of 'Sai Santosh', a real given name) must not be swept
    into a correction - it scored 0.4 against every vocabulary term in
    the threshold calibration, far below the 0.75 cutoff."""
    assert fuzzy_correct("I am Sai Santosh", VOCABULARY) == "I am Sai Santosh"


def test_fuzzy_correct_skips_short_words_entirely():
    """Below min_word_length, ratios are too noisy to trust (a short word
    is 'close' to almost anything by this metric)."""
    assert fuzzy_correct("so I am", VOCABULARY) == "so I am"


def test_fuzzy_correct_skips_multiword_vocabulary_entries():
    """Phrase-level fuzzy matching is a different, riskier problem than
    single-word matching and isn't attempted - entries with a space are
    ignored by fuzzy_correct (apply_replacements still handles phrases
    exactly, e.g. the 'rajivan' -> 'Rajiv Gandhi' default)."""
    vocab_with_phrase = VOCABULARY + ["Rajiv Gandhi University of Knowledge Technologies"]
    text = "Rajiv Gandi University"  # close to the phrase, but not a single word
    assert fuzzy_correct(text, vocab_with_phrase) == text


def test_fuzzy_correct_respects_custom_threshold():
    # 'Sai' vs every target scores ~0.4; an absurdly low threshold forces a match.
    assert fuzzy_correct("Sai", VOCABULARY, threshold=0.1, min_word_length=1) != "Sai"
    assert fuzzy_correct("Sai", VOCABULARY, threshold=0.75, min_word_length=1) == "Sai"


def test_fuzzy_correct_handles_empty_input():
    assert fuzzy_correct("", VOCABULARY) == ""
    assert fuzzy_correct("hello", []) == "hello"
