"""Intelligence Engine stages (docs/INTELLIGENCE_ENGINE.md §6).

Each stage is a pure function `(text, ctx) -> (new_text, [Edit, ...])`: no
I/O, no global state, and every change it makes is declared as an Edit so
the guard (flow/text/guard.py) can check it. Protected spans are never
passed to a stage's rules (see _chunks).
"""

import re
from functools import lru_cache

from flow.replacements import apply_replacements, fuzzy_correct
from flow.text.basic import FILLER_WORDS, PUNCTUATION_COMMANDS, _REPEAT, _TERMINAL_PUNCTUATION, _WHITESPACE
from flow.text import guard
from flow.text.guard import (
    ALL_PUNCTUATION, CORRECTION, NEGATIONS, NUMBER_WORDS, PROTECTED, SMART_PUNCTUATION, split_protected,
)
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


def _chunks(text, rule, fn, terms=None):
    """Runs fn(chunk, raw) on every unprotected chunk; fn appends
    (before, after, offset) to raw. Returns the text and Edits with offsets
    in the stage input. `terms`: extra spans to protect (dictionary words)."""
    out, edits, pos = [], [], 0
    for protected, chunk in split_protected(text, terms):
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
    return _chunks(text, "punctuation.spoken", _sub(_PUNCTUATION, _punctuation), ctx.term_pattern)


_FILLER = re.compile(r"\b(?:" + "|".join(FILLER_WORDS) + r")\b", re.IGNORECASE)


def fillers(text, ctx):
    text, edits = _chunks(text, "filler.remove", _sub(_FILLER, lambda m: ""), ctx.term_pattern)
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
    """Explicit self-correction between two values of one kind: numbers and
    times ("at 2 actually 3"), weekdays, dates, months, and names after
    "I mean"/"or rather" ("to John I mean Mary"). The old value and the
    trigger go; the new value stays."""
    return _chunks(text, "backtrack.correction", _sub(CORRECTION, lambda m: ""), ctx.term_pattern)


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


# ---- smart mode --------------------------------------------------------------

# A punctuation word right after one of these is a noun ("the comma"), and
# before one of these is part of a phrase ("period of", "comma-separated").
_NOUN_BEFORE = {"the", "a", "an", "this", "that", "each", "every", "one", "no", "your", "my",
                "his", "her", "its", "our", "their", "long", "short", "trial", "grace"}
_PHRASE_AFTER = {"of", "separated", "delimited", "key", "sign", "splice"}
_SMART_PUNCTUATION = re.compile(
    r"\s*\b(" + "|".join(re.escape(p) for p in sorted(guard.ALL_PUNCTUATION, key=len, reverse=True)) + r")\b\s*",
    re.IGNORECASE,
)
_LAST_WORD = re.compile(r"([^\W\d_]+)\W*$")
_NEXT_WORD = re.compile(r"\s*(-|[^\W\d_]+)")


def _smart_punctuation(match):
    before = _LAST_WORD.search(match.string, 0, match.start())
    after = _NEXT_WORD.match(match.string, match.end())
    if (before and before.group(1).lower() in _NOUN_BEFORE) or \
       (after and after.group(1).lower() in _PHRASE_AFTER | {"-"}) or \
       match.string[match.end(1):match.end(1) + 1] == "-":
        return match.group(0)
    literal, pad_after = guard.ALL_PUNCTUATION[match.group(1).lower()]
    return literal + (" " if pad_after else "")


def smart_punctuation(text, ctx):
    """Spoken punctuation plus "new paragraph", "colon", "exclamation point",
    skipping the word when it is used as a noun ("the comma", "a long
    period of time", "comma-separated")."""
    text, edits = _chunks(text, "punctuation.spoken", _sub(_SMART_PUNCTUATION, _smart_punctuation), ctx.term_pattern)
    text, more = _chunks(text, "whitespace.collapse", _sub(_SPACE_BEFORE_NEWLINE, lambda m: ""))
    return text, edits + more


_SPACE_BEFORE_NEWLINE = re.compile(r"[ \t]+(?=\n)")


_WORD = r"[^\W\d_]+(?:['’][^\W\d_]+)?"
_PHRASE_REPEAT = re.compile(r"\b((?:" + _WORD + r"\s+){1,5}" + _WORD + r")\s+\1\b", re.IGNORECASE)


def _restart(match):
    words = {w.lower() for w in match.group(1).split()}
    if words & (NUMBER_WORDS | NEGATIONS):
        return match.group(0)  # "not now not now", "one two one two" can be meant
    return match.group(1)


def false_starts(text, ctx):
    """A phrase of 2-6 words said twice in a row: "I think we I think we
    should" -> "I think we should". Single repeated words are `repeats`."""
    return _chunks(text, "false_start.repeat", _sub(_PHRASE_REPEAT, _restart), ctx.term_pattern)


def _valid_restart(edit, text, ctx):
    words, kept = edit.before.split(), edit.after.split()
    return (
        len(kept) >= 2 and edit.before.startswith(edit.after)
        and [w.casefold() for w in words] == [w.casefold() for w in kept] * 2
    )


guard.register("false_start.repeat", {"word", "name", "term"}, _valid_restart)


# Lists: "first ... second ...", "number one ... number two ...", "bullet point ..."
_ORDINALS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"]
_CARDINALS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
_MARKER = re.compile(
    r"(?P<sep>[.,;:!?]?\s*)\b(?P<marker>" + "|".join(_ORDINALS)
    + r"|number\s+(?:" + "|".join(_CARDINALS) + r"|[1-9]|10)|bullet\s+point)\b(?P<post>[,:]?)[ \t]*",
    re.IGNORECASE,
)


def _marker_value(marker: str):
    word = marker.lower().split()[-1]
    if marker.lower().startswith("bullet"):
        return ("bullet", None)
    if word in _ORDINALS:
        return ("ordinal", _ORDINALS.index(word) + 1)
    return ("number", _CARDINALS.index(word) + 1 if word in _CARDINALS else int(word))


@lru_cache(maxsize=32)  # the guard re-checks each edit against the same text
def _list_edits(text: str) -> tuple:
    protected = [(m.start(), m.end()) for m in PROTECTED.finditer(text)]
    candidates = []
    for m in _MARKER.finditer(text):
        if any(a <= m.start("marker") < b for a, b in protected):
            continue
        kind_value = _marker_value(m.group("marker"))
        clause_start = m.start() == 0 or bool(m.group("sep").strip()) or not text[:m.start()].strip()
        if kind_value[0] == "ordinal" and not m.group("post"):
            continue  # ordinals need their comma: "First, ..." - not "the first time", "First point."
        if not (clause_start or m.group("post")):
            continue  # "a number two pencil"
        if text[m.end():m.end() + 6].lower().startswith("of all"):
            continue  # "First of all, ..."
        candidates.append((m, *kind_value))

    runs, current = [], []
    for item in candidates:
        _, kind, value = item
        if current and kind == current[0][1] and (kind == "bullet" or value == current[-1][2] + 1):
            current.append(item)
        else:
            if len(current) >= 2:
                runs.append(current)
            current = [item] if kind == "bullet" or value == 1 else []
    if len(current) >= 2:
        runs.append(current)

    edits = []
    for run in runs:
        ends = [m.start() for m, _, _ in run[1:]] + [len(text)]
        if any(not re.search(r"\w", text[m.end():end]) for (m, _, _), end in zip(run, ends)):
            continue  # an empty item: not a spoken list
        for i, (m, kind, value) in enumerate(run):
            label = "- " if kind == "bullet" else f"{value}. "
            if i:
                prefix = "\n"
            else:
                lead, punct = text[:m.start()].strip(), m.group("sep").strip()
                prefix = "" if not lead else (punct + "\n" if punct in (".", "!", "?") else ":\n")
            edits.append(Edit("list.marker", m.group(0), prefix + label, m.start()))
    return tuple(edits)


def _apply(text: str, edits: list) -> str:
    out, pos = [], 0
    for edit in sorted(edits, key=lambda e: e.at):
        out.append(text[pos:edit.at])
        out.append(edit.after)
        pos = edit.at + len(edit.before)
    out.append(text[pos:])
    return "".join(out)


def lists(text, ctx):
    """Two or more spoken list markers in order become a numbered or
    bulleted list: "first, ... second, ..." (the comma is required),
    "number one ... number two ...", "bullet point ... bullet point ..."."""
    edits = list(_list_edits(text))
    return _apply(text, edits), edits


guard.register("list.marker", {"word", "name", "number"}, lambda edit, text, ctx: edit in _list_edits(text))


_SCRATCH = re.compile(r"\bscratch\s+that\b(?P<post>[.,!?]?)\s*", re.IGNORECASE)


@lru_cache(maxsize=32)
def _scratch_edits(text: str) -> tuple:
    edits, last_end = [], 0
    for m in _SCRATCH.finditer(text):
        before = text[:m.start()].rstrip()
        if not before or before[-1] not in ",.;!?":
            continue  # "don't scratch that", "scratch that itch"
        if not m.group("post") and m.end() != len(text):
            continue
        body = before[:-1]
        start = max(body.rfind(c) for c in ".!?\n") + 1
        while start < len(text) and text[start].isspace():
            start += 1
        start = max(start, last_end)
        if not text[start:m.start()].strip(" ,;.!?"):
            continue  # nothing before it to scratch
        edits.append(Edit("command.scratch_that", text[start:m.end()], "", start))
        last_end = m.end()
    return tuple(edits)


def scratch_that(text, ctx):
    """ "Meet Monday. Scratch that. Meet Tuesday." -> "Meet Tuesday." Only
    when "scratch that" stands alone between punctuation."""
    edits = list(_scratch_edits(text))
    return _apply(text, edits), edits


guard.register(
    "command.scratch_that", {"word", "name", "term", "number", "negation", "protected"},
    lambda edit, text, ctx: edit in _scratch_edits(text),
)


_SENTENCE_START = re.compile(r"(?:(?<=[.!?])[ \t]+|\n[ \t]*(?:\d+\.[ \t]+|-[ \t]+)?)(" + _WORD + r")")
_ABBREVIATIONS = {"e.g", "i.e", "etc", "vs", "dr", "mr", "mrs", "ms", "approx", "no", "fig", "st", "p.m", "a.m"}


def sentence_case(text, ctx):
    """Capital letter at the start of each sentence, paragraph and list item."""
    protected = [(m.start(), m.end()) for m in PROTECTED.finditer(text)]
    edits = []
    for m in _SENTENCE_START.finditer(text):
        word, at = m.group(1), m.start(1)
        if word[0] == word[0].upper() or any(a <= at < b for a, b in protected):
            continue
        previous = re.search(r"(\S+?)[.!?]\s*$", text[:m.start()])
        if previous and previous.group(1).lower().rstrip(".") in _ABBREVIATIONS:
            continue
        if any(a < m.start() <= b for a, b in protected):
            continue  # the full stop belongs to a file name or URL
        edits.append(Edit("casing.first_letter", word, word[0].upper() + word[1:], at))
    return _apply(text, edits), edits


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
    "smart_punctuation": smart_punctuation,
    "scratch_that": scratch_that,
    "false_starts": false_starts,
    "lists": lists,
    "sentence_case": sentence_case,
}
