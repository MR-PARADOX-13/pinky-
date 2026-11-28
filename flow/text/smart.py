"""
Mode 2 - Smart Cleanup (docs/PINKY_FLOW_ARCHITECTURE.md): an optional local
Ollama pass for the errors vocabulary/replacement/fuzzy correction can't
reach - content-word hallucinations ("booster flow" instead of
"WhisperFlow") and awkward phrasing, not just mis-spellings of known terms.

This is a deliberate, explicit exception to "no LLM in the dictation
pipeline": OFF by default (config.SMART_CLEANUP_ENABLED), local-only
(Ollama on 127.0.0.1, never a cloud API), and never required - any
failure (Ollama not running, model not pulled, timeout, or output that
fails the guard below) falls back to the input text unchanged, logged to
stderr, never raised to the caller.

The guard is intentionally looser than a "punctuation/casing only" guard
would be, since the whole point is fixing content-word hallucinations -
but it still bounds how much the LLM is allowed to change:
  - word count can't drift by more than max_word_count_change
  - every digit sequence in the input must appear, unchanged, in the output
    (numeric facts are never something an LLM pass gets to alter)
  - overall character similarity can't drop below min_similarity
These catch "rewrote/invented a different sentence", not "fixed a word".
"""

import re
import sys
from difflib import SequenceMatcher

import ollama


SYSTEM_PROMPT = (
    "You correct speech-to-text transcription errors in a single sentence "
    "or short passage. Fix mis-heard words, awkward phrasing, and grammar. "
    "Do not add, remove, or invent facts, numbers, or meaning. Do not add "
    "commentary, quotes, or explanation. Output ONLY the corrected text, "
    "nothing else."
)


class SmartCleanup:

    def __init__(
        self,
        model,
        host="http://127.0.0.1:11434",
        timeout=4.0,
        max_word_count_change=0.3,
        min_similarity=0.5,
    ):
        self.model = model
        self.timeout = timeout
        self.max_word_count_change = max_word_count_change
        self.min_similarity = min_similarity
        self._client = ollama.Client(host=host, timeout=timeout)

    def is_available(self):
        """Cheap check: Ollama reachable and `model` actually pulled.
        Not a guarantee clean() will succeed - clean() still handles its
        own failures - but lets a caller skip the attempt entirely."""
        try:
            pulled = [m.model for m in self._client.list().models]
            return self.model in pulled
        except Exception:
            return False

    def clean(self, text):
        """Returns cleaned text, or `text` unchanged on any failure or if
        the result fails the guard. Never raises, never required."""
        if not text or not text.strip():
            return text

        try:
            response = self._client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text},
                ],
                options={"temperature": 0},
            )
            cleaned = response["message"]["content"].strip()
        except Exception as error:
            print(
                f"Smart cleanup unavailable ({error}); using transcript as-is",
                file=sys.stderr,
            )
            return text

        if self._passes_guard(text, cleaned):
            return cleaned

        print(
            "Smart cleanup output rejected by guard; using transcript as-is",
            file=sys.stderr,
        )
        return text

    def _passes_guard(self, original, cleaned):
        if not cleaned:
            return False

        orig_words = original.split()
        clean_words = cleaned.split()
        if not orig_words:
            return False

        word_count_change = abs(len(clean_words) - len(orig_words)) / len(orig_words)
        if word_count_change > self.max_word_count_change:
            return False

        if re.findall(r"\d+", original) != re.findall(r"\d+", cleaned):
            return False

        similarity = SequenceMatcher(None, original.lower(), cleaned.lower()).ratio()
        if similarity < self.min_similarity:
            return False

        return True
