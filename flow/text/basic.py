"""Deterministic formatter (Phase 5, docs/IMPLEMENTATION_ROADMAP.md): all
transforms are reversible and conservative - no LLM, nothing that could
change meaning. Whisper already outputs punctuation and casing, so this
layer stays light (docs/PINKY_FLOW_ARCHITECTURE.md §4):

- Whitespace normalisation.
- Sentence-initial capitalisation.
- Terminal punctuation if missing.
- Collapse exact immediate word repeats ("the the") - only alphabetic
  words, never digit sequences (a repeated PIN/count is meaningful) and
  never inside a frozen span.
- Optional filler-word removal {um, uh, erm} - off by default.
- Optional spoken-punctuation commands ("new line", "comma", ...) - off
  by default; a real dictated sentence can easily contain the word
  "comma" or "period" and mean it literally.
- URL / path / `backtick code` / --flag / camelCase / snake_case /
  file.ext spans are frozen: none of the above ever touches them.
"""

import re

FILLER_WORDS = {"um", "uh", "erm"}

# phrase -> (literal, pad_after). pad_after=False for newline: "new
# line" shouldn't leave a trailing space before the next word.
PUNCTUATION_COMMANDS = {
    "new line": ("\n", False),
    "comma": (",", True),
    "full stop": (".", True),
    "period": (".", True),
    "question mark": ("?", True),
    "exclamation mark": ("!", True),
}

# Spans no rule below may alter. Not full grammars - just enough shape
# to recognise obviously code-y/URL-y tokens, longest alternative first
# so e.g. a URL isn't partially re-matched as a path.
_FROZEN = re.compile(
    r"""
    (?P<url>\bhttps?://\S+)
  | (?P<backtick>`[^`]*`)
  | (?P<path>(?:/[\w.\-]+){2,}/?)
  | (?P<filename>\b[\w\-]+\.[A-Za-z]{1,5}\b)
  | (?P<flag>--[A-Za-z][\w-]*)
  | (?P<camel>\b[a-z]+(?:[A-Z][a-z0-9]*)+\b)
  | (?P<snake>\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b)
    """,
    re.VERBOSE,
)

_REPEAT = re.compile(r"\b([A-Za-z]+)\b(?:\s+\1\b)+", re.IGNORECASE)
# Horizontal only: a blanket \s+ would collapse the literal "\n" that
# "new line" (spoken_punctuation) inserts right back into a space.
_WHITESPACE = re.compile(r"[ \t]+")
_TERMINAL_PUNCTUATION = (".", "!", "?")


def _split_frozen(text: str) -> list:
    """Returns [(is_frozen, chunk), ...] covering `text` exactly."""
    chunks = []
    pos = 0
    for match in _FROZEN.finditer(text):
        if match.start() > pos:
            chunks.append((False, text[pos:match.start()]))
        chunks.append((True, match.group(0)))
        pos = match.end()
    if pos < len(text):
        chunks.append((False, text[pos:]))
    return chunks


def _apply_punctuation_commands(text: str) -> str:
    def replace(match):
        literal, pad_after = PUNCTUATION_COMMANDS[match.group(1).lower()]
        return literal + (" " if pad_after else "")

    pattern = r"\s*\b(" + "|".join(re.escape(p) for p in PUNCTUATION_COMMANDS) + r")\b\s*"
    return re.sub(pattern, replace, text, flags=re.IGNORECASE)


def _remove_fillers(text: str) -> str:
    pattern = r"\b(?:" + "|".join(FILLER_WORDS) + r")\b"
    return re.sub(pattern, "", text, flags=re.IGNORECASE)


def format_basic(
    text: str,
    remove_fillers: bool = False,
    spoken_punctuation: bool = False,
) -> str:
    """The Mode 1 (Instant) output: deterministic, frozen-span-aware.

    Args:
        remove_fillers: strip {um, uh, erm}. Off by default.
        spoken_punctuation: turn "new line"/"comma"/etc. into literal
            punctuation. Off by default - these are real English words
            too.
    """
    if not text or not text.strip():
        return ""

    chunks = _split_frozen(text)

    processed = []
    for is_frozen, chunk in chunks:
        if is_frozen:
            processed.append(chunk)
            continue
        chunk = _WHITESPACE.sub(" ", chunk)
        if spoken_punctuation:
            chunk = _apply_punctuation_commands(chunk)
        if remove_fillers:
            chunk = _remove_fillers(chunk)
        chunk = _WHITESPACE.sub(" ", chunk)
        chunk = _REPEAT.sub(r"\1", chunk)
        processed.append(chunk)

    # Sentence-initial capitalisation: only the very first character of
    # the first free chunk. str.upper() is a no-op on scripts without
    # case (Telugu, digits, punctuation), so this is always safe.
    for i, (is_frozen, _) in enumerate(chunks):
        if not is_frozen and processed[i].strip():
            stripped_leading = len(processed[i]) - len(processed[i].lstrip())
            processed[i] = (
                processed[i][:stripped_leading]
                + processed[i][stripped_leading:stripped_leading + 1].upper()
                + processed[i][stripped_leading + 1:]
            )
            break

    result = "".join(processed).strip()
    if result and result[-1] not in _TERMINAL_PUNCTUATION:
        result += "."
    return result
