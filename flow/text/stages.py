"""Intelligence Engine stages (docs/INTELLIGENCE_ENGINE.md §6).

Each stage is a pure function `(text, ctx) -> (new_text, [Edit, ...])`: no
I/O, no global state, and every change it makes is declared as an Edit so
the guard (flow/text/guard.py) can check it. Protected spans are never
passed to a stage's rules (see _chunks).
"""

import re

from flow.replacements import apply_replacements, fuzzy_correct
from flow.text.basic import FILLER_WORDS, PUNCTUATION_COMMANDS, _REPEAT, _TERMINAL_PUNCTUATION, _WHITESPACE
from flow.text.guard import BACKTRACK, NEGATIONS, NUMBER_WORDS, PROTECTED, split_protected
from flow.text.model import Edit


def _sub(pattern, replace):
    """A chunk function that applies re.sub and records each change."""
    def fn(chunk, raw):
        def one(match):
            new = replace(match)
            if new != match.group(0):
                raw.append((match.group(0), new, match.start()))
            return new
        return pattern.sub(one, chunk)
    return fn


def _chunks(text, rule, fn):
    """Runs fn(chunk, raw) on every unprotected chunk; fn appends
    (before, after, offset) to raw. Returns the text and Edits with offsets
    in the stage input."""
    out, edits, pos = [], [], 0
    for protected, chunk in split_protected(text):
        if not protected:
            raw = []
            new = fn(chunk, raw)
            edits += [Edit(rule, before, after, pos + at) for before, after, at in raw]
            out.append(new)
        else:
            out.append(chunk)
        pos += len(chunk)
    return "".join(out), edits


def trim(text, ctx):
    stripped = text.strip()
    return stripped, ([Edit("whitespace.collapse", text, stripped, 0)] if stripped != text else [])


def replacements(text, ctx):
    return _chunks(text, "replacement.user", lambda chunk, raw: apply_replacements(chunk, ctx.replacements, raw))


def vocabulary(text, ctx):
    return _chunks(
        text, "vocabulary.fuzzy",
        lambda chunk, raw: fuzzy_correct(chunk, list(ctx.vocabulary), threshold=ctx.fuzzy_threshold, edits=raw),
    )


_collapse = _sub(_WHITESPACE, lambda m: " ")


def whitespace(text, ctx):
    return _chunks(text, "whitespace.collapse", _collapse)


_PUNCTUATION = re.compile(
    r"\s*\b(" + "|".join(re.escape(p) for p in PUNCTUATION_COMMANDS) + r")\b\s*", re.IGNORECASE
)


def _punctuation(match):
    literal, pad_after = PUNCTUATION_COMMANDS[match.group(1).lower()]
    return literal + (" " if pad_after else "")


def spoken_punctuation(text, ctx):
    return _chunks(text, "punctuation.spoken", _sub(_PUNCTUATION, _punctuation))


_FILLER = re.compile(r"\b(?:" + "|".join(FILLER_WORDS) + r")\b", re.IGNORECASE)


def fillers(text, ctx):
    text, edits = _chunks(text, "filler.remove", _sub(_FILLER, lambda m: ""))
    text, more = whitespace(text, ctx)
    return text, edits + more


def _collapse_repeat(match):
    # Repeated numbers and negations can be meant ("one one two", "no no"):
    # only ordinary words are collapsed, like digits in format_basic.
    word = match.group(1).lower()
    if word in NUMBER_WORDS or word in NEGATIONS:
        return match.group(0)
    return match.group(1)


def repeats(text, ctx):
    text, edits = whitespace(text, ctx)
    text, more = _chunks(text, "repeat.collapse", _sub(_REPEAT, _collapse_repeat))
    return text, edits + more


def backtrack(text, ctx):
    """Explicit self-correction of a number: "at 2 actually 3" -> "at 3"."""
    return _chunks(text, "backtrack.number", _sub(BACKTRACK, lambda m: ""))


_FIRST_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")


def casing(text, ctx):
    """Capital first letter (unless the text starts with a protected span)
    and an end full stop if there is no terminal punctuation."""
    stripped = text.strip()
    edits = [Edit("whitespace.collapse", text, stripped, 0)] if stripped != text else []
    if not stripped:
        return "", edits
    text = stripped
    first = _FIRST_WORD.match(text)
    protected = PROTECTED.match(text)
    if first and not protected and text[0] != text[0].upper():
        word = first.group(0)
        capital = word[0].upper() + word[1:]
        edits.append(Edit("casing.first_letter", word, capital, 0))
        text = capital + text[len(word):]
    if text[-1] not in _TERMINAL_PUNCTUATION:
        edits.append(Edit("casing.terminal", "", ".", len(text)))
        text += "."
    return text, edits


STAGES = {
    "trim": trim,
    "replacements": replacements,
    "vocabulary": vocabulary,
    "whitespace": whitespace,
    "spoken_punctuation": spoken_punctuation,
    "fillers": fillers,
    "backtrack": backtrack,
    "repeats": repeats,
    "casing": casing,
}
