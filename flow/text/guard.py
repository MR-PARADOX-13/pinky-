"""Meaning guard for the Intelligence Engine (docs/INTELLIGENCE_ENGINE.md §5).

A stage may only change what it declares in its edits, and each edit must
pass its rule's validator. The guard compares the stage's input and output
as multisets of meaning tokens - protected spans (URLs, emails, paths, code,
flags...), numbers with units, negations, dictionary terms, names and plain
words - and every token that disappeared or appeared must be covered by an
edit whose rule is allowed to touch that kind of token.

So an explicit correction ("2 actually 3" -> "3", rule backtrack.correction,
validated against the text) may remove the 2, while a stage that silently
turns 2 into 3, or drops a "not", is rejected and rolled back.

Passing the guard does not prove the meaning is unchanged: it proves that
every change was declared, of an allowed kind, and structurally valid.
"""

import re
from collections import Counter
from functools import lru_cache

from flow.text.basic import FILLER_WORDS, PUNCTUATION_COMMANDS

# Smart mode adds these to the light-mode commands (flow/text/stages.py).
SMART_PUNCTUATION = {
    "new paragraph": ("\n\n", False),
    "colon": (":", True),
    "exclamation point": ("!", True),
}
ALL_PUNCTUATION = {**PUNCTUATION_COMMANDS, **SMART_PUNCTUATION}

PROTECTED = re.compile(
    r"""
    (?P<email>\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b)
  | (?P<url>\b(?:https?|ftp)://\S+|\bwww\.\S+)
  | (?P<backtick>`[^`]*`)
  | (?P<path>(?:~|\.{1,2})?(?:/[\w.\-]+){2,}/?|~/[\w.\-/]*|\./[\w.\-/]+)
  | (?P<version>\bv\d+(?:\.\d+)+\b)
  | (?P<filename>\b[\w\-]+\.[A-Za-z]{1,5}\b)
  | (?P<flag>(?<![\w-])--?[A-Za-z][\w-]*)
  | (?P<camel>\b[a-z]+(?:[A-Z][a-z0-9]*)+\b)
  | (?P<snake>\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b)
  | (?P<code>(?<!\S)\S*?(?:[=<>|&$;{}\[\]\\^]|::|->|\(\))\S*)
    """,
    re.VERBOSE,
)

NUMBER_WORDS = {
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "thirty",
    "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
    "thousand", "million", "billion",
}
NEGATIONS = {
    "not", "no", "never", "nothing", "nobody", "none", "neither", "nor",
    "without", "cannot", "nowhere",
}
_UNIT = r"(?:%|°[CF]|(?:ms|kb|mb|gb|tb|km|cm|mm|kg|lbs?|hrs?|mins?|px|am|pm|[smhgk])\b)"
DIGITS = r"(?<![\w.])\d+(?:[.,:]\d+)*(?:\s?" + _UNIT + r")?"
NUMBER = r"(?:" + DIGITS + r"|\b(?:" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")\b)"
_TOKEN = re.compile(r"(?P<num>" + DIGITS + r")|(?P<word>[^\W\d_]+(?:['’][^\W\d_]+)*)", re.IGNORECASE)


@lru_cache(maxsize=256)  # stages and the guard split the same texts; result is a tuple
def split_protected(text: str, extra=None) -> tuple:
    """[(is_protected, chunk), ...] covering `text` exactly. `extra` is an
    optional compiled pattern of more spans to protect (dictionary terms)."""
    chunks, pos = [], 0
    for match in PROTECTED.finditer(text):
        if match.start() > pos:
            chunks.append((False, text[pos:match.start()]))
        chunks.append((True, match.group(0)))
        pos = match.end()
    if pos < len(text):
        chunks.append((False, text[pos:]))
    if extra is None:
        return tuple(chunks)
    out = []
    for protected, chunk in chunks:
        out += [(True, chunk)] if protected else split_by(chunk, extra)
    return tuple(out)


def split_by(text: str, pattern) -> list:
    chunks, pos = [], 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            chunks.append((False, text[pos:match.start()]))
        chunks.append((True, match.group(0)))
        pos = match.end()
    if pos < len(text):
        chunks.append((False, text[pos:]))
    return chunks


def _classify(word: str, terms) -> tuple:
    lower = word.lower()
    if lower in NUMBER_WORDS:
        return ("number", lower)
    if lower in NEGATIONS or lower.endswith(("n't", "n’t")):
        return ("negation", lower)
    if lower in terms:
        return ("term", lower)
    if word[0].isupper() and word != "I":
        return ("name", word)
    return ("word", lower)


@lru_cache(maxsize=256)  # one stage's output is the next one's input; callers must not mutate the result
def tokens(text: str, terms=frozenset()) -> Counter:
    """Meaning tokens of `text` as a multiset of (kind, key)."""
    found = Counter()
    for protected, chunk in split_protected(text):
        if protected:
            # Sentence punctuation after a URL/path is not part of it.
            found[("protected", chunk.rstrip(".,!?:;"))] += 1
            continue
        for match in _TOKEN.finditer(chunk):
            if match.group("num"):
                found[("number", re.sub(r"\s+", "", match.group(0).lower()))] += 1
            else:
                found[_classify(match.group(0), terms)] += 1
    return found


# Which kinds of token each rule may remove or add. A rule not listed here
# is not authorised to change anything. Stages with their own detectors add
# rules through register().
SCOPE = {
    "replacement.user": {"word", "name", "term", "number", "negation", "protected"},
    "vocabulary.fuzzy": {"word", "name", "term"},
    "whitespace.collapse": set(),
    "punctuation.spoken": {"word", "name"},
    "filler.remove": {"word", "name"},
    "repeat.collapse": {"word", "name", "term"},
    "casing.first_letter": {"word", "name"},
    "casing.terminal": set(),
    "backtrack.correction": {"number", "word", "name", "term"},
}
VALIDATORS = {}


def register(rule: str, scope: set, validator) -> None:
    """validator(edit, stage_input, ctx) -> bool."""
    SCOPE[rule] = set(scope)
    VALIDATORS[rule] = validator


# ---- explicit corrections: "<old> <trigger> <new>" with old and new of one kind
_TRIGGERS = ("actually", "i mean", "sorry", "or rather", "make that", "scratch that")
_NAME_TRIGGERS = ("i mean", "or rather")  # "actually"/"sorry" between names is too often ordinary speech
_WEEKDAY = r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
_MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
_ORDINAL = r"\d{1,2}(?:st|nd|rd|th)"
_DATE = (r"\b" + _MONTH + r"\s+\d{1,2}(?:st|nd|rd|th)?\b"
         r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?" + _MONTH + r"\b"
         r"|\bthe\s+" + _ORDINAL + r"\b")
_NAME = r"(?-i:\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b)"


def _correction(kind: str, value: str, triggers) -> str:
    trigger = "|".join(t.replace(" ", r"\s+") for t in triggers)
    return rf"(?P<{kind}>{value}),?\s+(?:{trigger}),?\s+(?={value})"


# One alternation, so a single pass reports offsets in the stage's input.
CORRECTION = re.compile(
    "|".join([
        _correction("date", _DATE, _TRIGGERS),
        _correction("weekday", _WEEKDAY, _TRIGGERS),
        _correction("month", r"\b" + _MONTH + r"\b", _TRIGGERS),
        _correction("number", NUMBER, _TRIGGERS),
        _correction("name", _NAME, _NAME_TRIGGERS),
    ]),
    re.IGNORECASE,
)


def _valid(edit, text: str, ctx) -> bool:
    """Structural check that an edit is what its rule says it is."""
    rule, before, after = edit.rule, edit.before, edit.after
    words = before.split()
    if rule in VALIDATORS:
        return bool(VALIDATORS[rule](edit, text, ctx))
    if rule == "replacement.user":
        return ctx.replacements.get(before.lower()) == after
    if rule == "vocabulary.fuzzy":
        return after in ctx.vocabulary and before.lower() != after.lower()
    if rule == "whitespace.collapse":
        return before.split() == after.split()
    if rule == "punctuation.spoken":
        command = ALL_PUNCTUATION.get(" ".join(words).lower())
        return command is not None and after.strip() == command[0].strip()
    if rule == "filler.remove":
        return before.strip().lower() in FILLER_WORDS and not after.strip()
    if rule == "repeat.collapse":
        return len(words) >= 2 and all(w.lower() == words[0].lower() for w in words) and after == words[0]
    if rule == "casing.first_letter":
        return before.casefold() == after.casefold()
    if rule == "casing.terminal":
        return before == "" and after == "."
    if rule == "backtrack.correction":
        # Only an explicit "<old> <trigger> <new>" of one kind found at that
        # very place in the stage input; the lookahead requires <new>.
        match = CORRECTION.match(text, edit.at)
        return after == "" and match is not None and match.group(0) == before
    return False


def check(before: str, after: str, edits, ctx) -> str:
    """'' if the change from `before` to `after` is fully authorised by
    `edits`, else the reason it is not."""
    if before == after and not edits:
        return ""
    for edit in edits:
        if edit.rule not in SCOPE or not _valid(edit, before, ctx):
            return f"edit not valid for rule {edit.rule}: {edit.before!r} -> {edit.after!r}"

    old, new = tokens(before, ctx.terms), tokens(after, ctx.terms)
    for changed, side in ((old - new, "before"), (new - old, "after")):
        for (kind, key), count in changed.items():
            covered = sum(
                tokens(getattr(edit, side), ctx.terms)[(kind, key)]
                for edit in edits
                if kind in SCOPE[edit.rule]
            )
            if covered < count:
                verb = "removed" if side == "before" else "added"
                return f"{kind} {key!r} {verb} without an authorised edit"
    return ""
