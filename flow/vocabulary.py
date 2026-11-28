"""
Custom vocabulary for dictation: proper nouns and jargon that Whisper's
training data doesn't anchor well (names, universities, project names).

Fed to faster-whisper as `hotwords`, which biases decoding toward these
words without requiring them to be spoken, and without the "continue this
text" behavior initial_prompt has (which can bleed into the transcript).

File format: one phrase per line, '#' comments, blank lines ignored.
"""

from pathlib import Path

DEFAULT_VOCABULARY = [
    "Pinky",
    "Santosh",
    "RGUKT",
    "Rajiv Gandhi University of Knowledge Technologies",
    "WhisperFlow",
    "Linux",
    "Ubuntu",
    "Ollama",
]


def load_vocabulary_list(path: Path) -> list:
    """Load vocabulary from `path` as a list of phrases, creating it with
    defaults if missing. Used directly by fuzzy_correct() (flow/replacements.py),
    which needs each phrase separate, unlike the space-joined hotwords string.
    """
    path = Path(path)

    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# One name or phrase per line. Fed to the STT model to improve\n"
            "# recognition of proper nouns. Lines starting with # are ignored.\n"
            + "\n".join(DEFAULT_VOCABULARY)
            + "\n"
        )

    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def load_vocabulary(path: Path) -> str:
    """Load vocabulary from `path`, creating it with defaults if missing.

    Returns a single string suitable for faster-whisper's `hotwords` param
    (space-joined phrases), or "" if the file is empty.
    """
    return " ".join(load_vocabulary_list(path))
