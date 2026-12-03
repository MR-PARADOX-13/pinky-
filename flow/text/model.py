"""Data passed through the Intelligence Engine (docs/INTELLIGENCE_ENGINE.md §4)."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Edit:
    rule: str      # e.g. "backtrack.correction"; flow/text/guard.py SCOPE lists them
    before: str
    after: str
    at: int        # offset in the text the stage received


@dataclass(frozen=True)
class Context:
    """Everything a stage may read. Built once per settings change."""
    replacements: dict = field(default_factory=dict)   # lower-cased keys
    vocabulary: tuple = ()
    terms: frozenset = frozenset()                     # lower-cased single-word dictionary terms
    fuzzy_threshold: float = None
    term_pattern: object = None                        # compiled; None = terms not protected


@dataclass(frozen=True)
class StageResult:
    name: str
    input: str
    output: str              # == input unless status is "applied"
    edits: tuple
    duration_ms: float
    status: str              # applied | unchanged | rolled_back | failed
    reason: str = ""


@dataclass(frozen=True)
class Result:
    raw: str                 # the speech engine's text, untouched
    final: str               # what is delivered
    mode: str
    stages: tuple = ()

    @property
    def edits(self) -> tuple:
        return tuple(e for s in self.stages if s.status == "applied" for e in s.edits)

    @property
    def rejected(self) -> tuple:
        return tuple(s for s in self.stages if s.status in ("rolled_back", "failed"))

    @property
    def duration_ms(self) -> float:
        return sum(s.duration_ms for s in self.stages)
