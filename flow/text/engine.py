"""Pinky Intelligence Engine (docs/INTELLIGENCE_ENGINE.md).

    engine = TextEngine(mode="light", replacements=..., vocabulary=...)
    result = engine.process(raw)      # never raises
    result.final, result.raw, result.stages

Modes:
- raw:   trim only.
- light: today's formatter (default) - replacements, vocabulary correction,
         whitespace, optional spoken punctuation / fillers, repeated words,
         capital + full stop.
- smart: light + filler removal + explicit number self-corrections.

Each stage runs under the guard (flow/text/guard.py): a stage that raises or
makes an unauthorised change is rolled back on its own and the rest of the
pipeline continues from its input.
"""

from time import perf_counter

from flow.text.guard import check
from flow.text.model import Context, Result, StageResult
from flow.text.stages import STAGES

MODES = ("raw", "light", "smart")


class TextEngine:
    def __init__(
        self,
        mode: str = "light",
        replacements: dict = None,
        vocabulary=(),
        fuzzy_threshold: float = None,
        remove_fillers: bool = False,
        spoken_punctuation: bool = False,
    ):
        if mode not in MODES:
            raise ValueError(f"unknown text mode {mode!r}; expected one of {MODES}")
        self.mode = mode
        self.context = Context(
            replacements={k.lower(): v for k, v in (replacements or {}).items()},
            vocabulary=tuple(vocabulary),
            terms=frozenset(v.lower() for v in vocabulary if " " not in v),
            fuzzy_threshold=fuzzy_threshold,
        )
        if mode == "raw":
            self.stages = ["trim"]
        else:
            self.stages = ["replacements"]
            if fuzzy_threshold is not None and vocabulary:
                self.stages.append("vocabulary")
            self.stages.append("whitespace")
            if spoken_punctuation:
                self.stages.append("spoken_punctuation")
            if remove_fillers or mode == "smart":
                self.stages.append("fillers")
            if mode == "smart":
                self.stages.append("backtrack")
            self.stages += ["repeats", "casing"]

    def process(self, raw: str) -> Result:
        text = raw or ""
        results = []
        for name in self.stages:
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
