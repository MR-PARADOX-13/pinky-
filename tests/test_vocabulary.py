from flow.vocabulary import load_vocabulary, load_vocabulary_list, DEFAULT_VOCABULARY


def test_creates_default_file_when_missing(tmp_path):
    path = tmp_path / "pinky" / "vocabulary.txt"
    assert not path.exists()

    vocab = load_vocabulary(path)

    assert path.exists()
    for word in DEFAULT_VOCABULARY:
        assert word in vocab


def test_loads_existing_file_without_overwriting(tmp_path):
    path = tmp_path / "vocabulary.txt"
    path.write_text("Santosh\nRGUKT\n")

    vocab = load_vocabulary(path)

    assert vocab == "Santosh RGUKT"


def test_ignores_comments_and_blank_lines(tmp_path):
    path = tmp_path / "vocabulary.txt"
    path.write_text("# comment\n\nPinky\n\n# another\nOllama\n")

    vocab = load_vocabulary(path)

    assert vocab == "Pinky Ollama"


def test_empty_file_returns_empty_string(tmp_path):
    path = tmp_path / "vocabulary.txt"
    path.write_text("# only comments\n")

    assert load_vocabulary(path) == ""


def test_load_vocabulary_list_keeps_multiword_phrases_unsplit(tmp_path):
    path = tmp_path / "vocabulary.txt"
    path.write_text("Pinky\nRajiv Gandhi University of Knowledge Technologies\n")

    vocab = load_vocabulary_list(path)

    assert vocab == ["Pinky", "Rajiv Gandhi University of Knowledge Technologies"]


def test_load_vocabulary_is_consistent_with_load_vocabulary_list(tmp_path):
    path = tmp_path / "vocabulary.txt"
    path.write_text("Pinky\nSantosh\n")

    assert load_vocabulary(path) == " ".join(load_vocabulary_list(path))
