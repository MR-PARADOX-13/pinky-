import numpy as np
import pytest

from flow.stt.wer import corpus_wer, edit_distance, normalize


def test_normalize_ignores_case_punctuation_and_hyphens():
    assert normalize("Hello, World! It's well-known.") == ["hello", "world", "it's", "well", "known"]
    assert normalize("'Quoted' text") == ["quoted", "text"]


def test_edit_distance_counts_each_error_type():
    ref = "the cat sat on the mat".split()

    assert edit_distance(ref, ref) == 0
    assert edit_distance(ref, "the cat sat on mat".split()) == 1          # deletion
    assert edit_distance(ref, "the cat sat on the red mat".split()) == 1  # insertion
    assert edit_distance(ref, "the dog sat on the mat".split()) == 1      # substitution
    assert edit_distance(ref, []) == 6
    assert edit_distance([], "extra words".split()) == 2


def test_corpus_wer_weights_by_reference_length():
    pairs = [
        ("one two three four", "one two three four"),
        ("a b", "a c"),
    ]
    assert corpus_wer(pairs) == pytest.approx(1 / 6)
    assert corpus_wer([("HELLO WORLD", "hello, world.")]) == 0


def _local_model(name):
    from faster_whisper.utils import download_model

    try:
        download_model(name, local_files_only=True)
    except Exception:
        pytest.skip(f"Whisper model {name} not downloaded")


def test_english_transcription_of_fixture(speech_en):
    _local_model("base")
    from flow.stt.faster_whisper import FasterWhisperSTT

    stt = FasterWhisperSTT(model="base", language="en", local_files_only=True)
    text = stt.transcribe(speech_en)

    reference = "Pinky is listening, so please speak clearly. The final words must never be cut off."
    assert corpus_wer([(reference, text)]) <= 0.15
    assert normalize(text)[-2:] == ["cut", "off"]  # last words kept


def test_transcribe_handles_empty_and_silent_audio():
    _local_model("base")
    from flow.stt.faster_whisper import FasterWhisperSTT

    stt = FasterWhisperSTT(model="base", language="en", local_files_only=True)

    assert stt.transcribe(None) == ""
    assert stt.transcribe(np.zeros(0, dtype=np.float32)) == ""
    assert stt.transcribe(np.zeros(32000, dtype=np.float32)) == ""


def test_language_auto_lets_whisper_detect_and_a_code_is_forced():
    from unittest.mock import MagicMock, patch
    from flow.stt.faster_whisper import FasterWhisperSTT
    with patch("flow.stt.faster_whisper.WhisperModel") as model_class:
        model = model_class.return_value
        model.model.is_multilingual = True
        model.transcribe.return_value = ([], None)
        stt = FasterWhisperSTT("base", language="en")
        audio = np.ones(1600, dtype=np.float32)
        for setting, expected in (("auto", None), ("te", "te"), (None, "en")):
            stt.transcribe(audio, language=setting)
            assert model.transcribe.call_args.kwargs["language"] == expected
        model.model.is_multilingual = False  # .en models never get a language
        stt.transcribe(audio, language="hi")
        assert model.transcribe.call_args.kwargs["language"] is None
