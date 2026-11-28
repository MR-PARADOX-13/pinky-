"""
Deterministic post-transcription replacements for recurring STT mistakes
(e.g. "viscoflow" -> "WhisperFlow"). Case-insensitive matching, whole-word/
whole-phrase only (word-boundary regex), applied in longest-pattern-first
order so multi-word fixes aren't pre-empted by single-word ones.

File format: "wrong => right" per line, '#' comments, blank lines ignored.
"""

import re
from pathlib import Path

DEFAULT_REPLACEMENTS = {
    "viscoflow": "WhisperFlow",
    "rajivan": "Rajiv Gandhi",
}


def load_replacements(path: Path) -> dict:
    """Load replacement map from `path`, creating it with defaults if missing."""
    path = Path(path)

    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# One fix per line: wrong => right\n"
            "# Case-insensitive, whole-word match. Lines starting with # are ignored.\n"
            + "\n".join(f"{wrong} => {right}" for wrong, right in DEFAULT_REPLACEMENTS.items())
            + "\n"
        )

    replacements = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        wrong, _, right = line.partition("=>")
        wrong, right = wrong.strip(), right.strip()
        if wrong and right:
            replacements[wrong] = right

    return replacements


def apply_replacements(text: str, replacements: dict) -> str:
    """Apply `replacements` to `text`: case-insensitive, whole-word, longest first."""
    if not text or not replacements:
        return text

    # Longest pattern first so multi-word phrases aren't shadowed by a
    # single word inside them.
    for wrong in sorted(replacements, key=len, reverse=True):
        right = replacements[wrong]
        pattern = r"\b" + re.escape(wrong) + r"\b"
        text = re.sub(pattern, right, text, flags=re.IGNORECASE)

    return text
