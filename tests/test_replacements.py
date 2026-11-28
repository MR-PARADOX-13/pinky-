from flow.replacements import load_replacements, apply_replacements, DEFAULT_REPLACEMENTS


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
