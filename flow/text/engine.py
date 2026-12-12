"""Pinky Intelligence Engine (docs/INTELLIGENCE_ENGINE.md).

    engine = TextEngine(mode="light", replacements=..., vocabulary=...)
    result = engine.process(raw)      # never raises
    result.final, result.raw, result.stages

Modes:
- raw:   trim only.
- light: today's formatter (default) - replacements, vocabulary correction,
         whitespace, optional spoken punctuation / fillers, repeated words,
         capital + full stop.
- smart: light + filler removal (always), and as enabled: explicit
         corrections ("2 actually 3", "Monday I mean Tuesday", "scratch
         that"), false starts, spoken punctuation incl. paragraphs, lists,
         sentence capitals.
English-only rules are skipped unless the language is English.

Each stage runs under the guard (flow/text/guard.py): a stage that raises or
makes an unauthorised change is rolled back on its own and the rest of the
pipeline continues from its input.
"""

import re
from time import perf_counter

from flow.text.guard import check
from flow.text.model import Context, Edit, Result, StageResult
from flow.text.stages import STAGES

MODES = ("raw", "light", "smart")


ENGLISH_ONLY = {"spoken_punctuation", "smart_punctuation", "fillers", "backtrack", "scratch_that",
                "false_starts", "lists"}


def _mostly_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return not letters or sum(c < "\u0250" for c in letters) * 2 >= len(letters)


class TextEngine:
    def __init__(
        self,
        mode: str = "light",
        replacements: dict = None,
        vocabulary=(),
        fuzzy_threshold: float = None,
        remove_fillers: bool = False,
        spoken_punctuation: bool = False,
        self_corrections: bool = True,
        false_starts: bool = True,
        lists: bool = True,
        protect_terms: bool = True,
        language: str = "en",
        snippets: dict = None,
    ):
        if mode not in MODES:
            raise ValueError(f"unknown text mode {mode!r}; expected one of {MODES}")
        self.mode = mode
        self.snippets = dict(snippets or {}) if mode != "raw" else {}  # normalized trigger -> text
        terms = [v for v in vocabulary if v.strip()]
        term_pattern = None
        if protect_terms and terms:
            term_pattern = re.compile(
                r"\b(?:" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")\b",
                re.IGNORECASE,
            )
        self.context = Context(
            replacements={k.lower(): v for k, v in (replacements or {}).items()},
            vocabulary=tuple(vocabulary),
            terms=frozenset(v.lower() for v in vocabulary if " " not in v),
            fuzzy_threshold=fuzzy_threshold,
            term_pattern=term_pattern,
        )
        smart = mode == "smart"
        wanted = {
            "spoken_punctuation": spoken_punctuation and not smart,
            "smart_punctuation": spoken_punctuation and smart,
            "fillers": remove_fillers or smart,
            "backtrack": smart and self_corrections,
            "scratch_that": smart and self_corrections,
            "false_starts": smart and false_starts,
            "lists": smart and lists,
        }
        # English rules are not applied to other or unknown languages.
        english = (language or "").lower().startswith("en")
        if mode == "raw":
            self.stages = ["trim"]
        else:
            order = ["replacements", "vocabulary", "whitespace", "spoken_punctuation", "smart_punctuation",
                     "fillers", "backtrack", "scratch_that", "false_starts", "repeats", "lists",
                     "sentence_case", "casing"]
            on = {
                **wanted,
                "replacements": True,
                "vocabulary": fuzzy_threshold is not None and bool(vocabulary),
                "whitespace": True,
                "repeats": True,
                "sentence_case": smart,
                "casing": True,
            }
            self.stages = [n for n in order if on[n] and (english or n not in ENGLISH_ONLY)]

    @classmethod
    def from_settings(cls, settings: dict, **kwargs) -> "TextEngine":
        """kwargs: replacements, vocabulary, fuzzy_threshold, language, snippets."""
        return cls(
            mode=settings["text_mode"],
            remove_fillers=settings["remove_fillers"],
            spoken_punctuation=settings["spoken_punctuation"],
            self_corrections=settings["self_corrections"],
            false_starts=settings["false_starts"],
            lists=settings["lists"],
            protect_terms=settings["protect_terms"],
            **kwargs,
        )
    def process(self, raw: str) -> Result:
        text = raw or ""
        if self.snippets:
            from flow.snippets import normalize
            expansion = self.snippets.get(normalize(text))
            if expansion is not None:  # the whole dictation was a trigger
                edit = Edit("snippet", text, expansion, 0)
                return Result(text, expansion, self.mode,
                              (StageResult("snippets", text, expansion, (edit,), 0.0, "applied"),))
        results = []
        stages = self.stages
        if not _mostly_latin(text):
            # The language setting says English but this text is not: no
            # English word rules on it.
            stages = [n for n in stages if n not in ENGLISH_ONLY]
        for name in stages:
            started = perf_counter()
            try:
                output, edits = STAGES[name](text, self.context)
                reason = check(text, output, edits, self.context)
                status = "rolled_back" if reason else ("applied" if output != text else "unchanged")
            except Exception as error:  # a broken stage must never lose the dictation
                output, edits, status, reason = text, [], "failed", f"{type(error).__name__}: {error}"
            if status in ("rolled_back", "failed"):
                output = text
            results.append(StageResult(
                name, text, output, tuple(edits), (perf_counter() - started) * 1000, status, reason,
            ))
            text = output
        return Result(raw or "", text, self.mode, tuple(results))
