"""Snippets: say a trigger phrase on its own, get stored text.

File: ~/.config/pinky/snippets.txt, one per line: "trigger => text".
'#' starts a comment line; "\\n" in the text is a line break.

A snippet fires only when the whole dictation is the trigger (case,
punctuation and surrounding spaces ignored), so it never fires inside
ordinary speech. The expansion is delivered as stored: no later stage
touches it.
"""

import re
from pathlib import Path

_NOT_WORD = re.compile(r"[^\w']+")


def normalize(text: str) -> str:
    return " ".join(_NOT_WORD.sub(" ", text.lower()).split())


def parse(text: str) -> dict:
    """{normalized trigger: expansion}. Lines without '=>' or with an
    empty side are ignored."""
    snippets = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=>" not in line:
            continue
        trigger, expansion = line.split("=>", 1)
        key = normalize(trigger)
        expansion = expansion.strip().replace("\\n", "\n")
        if key and expansion:
            snippets[key] = expansion
    return snippets


def load_snippets(path: Path) -> dict:
    try:
        return parse(Path(path).read_text())
    except (OSError, UnicodeDecodeError):
        return {}
