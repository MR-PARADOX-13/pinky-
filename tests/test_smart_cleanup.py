"""Tests for the optional Smart Cleanup (Mode 2) Ollama pass.

Mocked tests cover the guard logic and failure handling in isolation.
One test (test_real_ollama_without_pulled_model_falls_back_silently)
deliberately does NOT mock anything - it hits the real local Ollama
server (confirmed running on the reference machine, with no model
pulled) to prove the silent-fallback guarantee against real infra, not
just a mock of it. Skipped automatically if no Ollama server answers.
"""

from unittest.mock import MagicMock, patch

import pytest

from flow.text.smart import SmartCleanup


def _cleanup(**overrides):
    kwargs = dict(model="qwen2.5:1.5b", host="http://127.0.0.1:11434", timeout=4.0)
    kwargs.update(overrides)
    with patch("flow.text.smart.ollama.Client"):
        return SmartCleanup(**kwargs)


def _mock_chat_response(content):
    return {"message": {"content": content}}


def test_clean_returns_text_unchanged_on_empty_input():
    cleanup = _cleanup()
    assert cleanup.clean("") == ""
    assert cleanup.clean("   ") == "   "


def test_clean_accepts_a_good_correction():
    cleanup = _cleanup()
    cleanup._client.chat.return_value = _mock_chat_response(
        "I am building Pinky as an alternative for WhisperFlow."
    )

    result = cleanup.clean("I am building you as an alternative for booster flow.")

    assert result == "I am building Pinky as an alternative for WhisperFlow."


def test_clean_falls_back_when_ollama_raises():
    cleanup = _cleanup()
    cleanup._client.chat.side_effect = ConnectionError("not running")

    result = cleanup.clean("hello world")

    assert result == "hello world"


def test_clean_falls_back_when_response_is_empty():
    cleanup = _cleanup()
    cleanup._client.chat.return_value = _mock_chat_response("")

    result = cleanup.clean("hello world")

    assert result == "hello world"


def test_guard_rejects_large_word_count_change():
    cleanup = _cleanup(max_word_count_change=0.3)
    original = "one two three four five six seven eight nine ten"  # 10 words
    cleaned = "one two three"  # 3 words, 70% shorter - way over the 30% bound

    assert cleanup._passes_guard(original, cleaned) is False


def test_guard_accepts_small_word_count_change():
    cleanup = _cleanup(max_word_count_change=0.3)
    original = "one two three four five six seven eight nine ten"
    cleaned = "one two three four five six seven eight nine ten eleven"  # +1 word, 10%

    assert cleanup._passes_guard(original, cleaned) is True


def test_guard_rejects_changed_numbers():
    cleanup = _cleanup()
    original = "meet me at 5 pm on the 3rd"
    cleaned = "meet me at 6 pm on the 3rd"  # 5 -> 6: a fact changed, never allowed

    assert cleanup._passes_guard(original, cleaned) is False


def test_guard_accepts_unchanged_numbers():
    cleanup = _cleanup()
    original = "meet me at 5 pm on the 3rd"
    cleaned = "meet me at 5 PM on the 3rd"  # casing changed, numbers identical

    assert cleanup._passes_guard(original, cleaned) is True


def test_guard_rejects_low_similarity():
    cleanup = _cleanup(min_similarity=0.5)
    original = "I am building Pinky as a dictation tool"
    cleaned = "The weather today is quite pleasant and sunny"  # unrelated sentence

    assert cleanup._passes_guard(original, cleaned) is False


def test_clean_rejects_and_falls_back_when_guard_fails():
    cleanup = _cleanup()
    cleanup._client.chat.return_value = _mock_chat_response(
        "The weather today is quite pleasant and sunny"
    )

    result = cleanup.clean("I am building Pinky as a dictation tool")

    assert result == "I am building Pinky as a dictation tool"


def test_is_available_true_when_model_is_pulled():
    cleanup = _cleanup(model="qwen2.5:1.5b")
    fake_model = MagicMock(model="qwen2.5:1.5b")
    cleanup._client.list.return_value = MagicMock(models=[fake_model])

    assert cleanup.is_available() is True


def test_is_available_false_when_model_not_pulled():
    cleanup = _cleanup(model="qwen2.5:1.5b")
    cleanup._client.list.return_value = MagicMock(models=[])

    assert cleanup.is_available() is False


def test_is_available_false_when_ollama_unreachable():
    cleanup = _cleanup()
    cleanup._client.list.side_effect = ConnectionError("refused")

    assert cleanup.is_available() is False


# --- Real infrastructure test, not mocked ---

def _ollama_server_reachable():
    try:
        import ollama
        ollama.Client(host="http://127.0.0.1:11434", timeout=1.0).list()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _ollama_server_reachable(), reason="no local Ollama server to test against")
def test_real_ollama_without_pulled_model_falls_back_silently():
    """Confirmed on the reference machine: Ollama server is running but
    no model is pulled. clean() must return the input unchanged, not
    raise - this is the actual state most contributors will have."""
    cleanup = SmartCleanup(model="a-model-nobody-has-pulled:latest", timeout=2.0)

    result = cleanup.clean("this should come back exactly as it went in")

    assert result == "this should come back exactly as it went in"
    assert cleanup.is_available() is False
