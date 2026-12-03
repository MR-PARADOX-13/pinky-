"""
Deterministic post-transcription replacements for recurring STT mistakes
(e.g. "viscoflow" -> "WhisperFlow"). Case-insensitive matching, whole-word/
whole-phrase only (word-boundary regex), applied in longest-pattern-first
order so multi-word fixes aren't pre-empted by single-word ones.

File format: "wrong => right" per line, '#' comments, blank lines ignored.
"""

import re
from difflib import SequenceMatcher
from pathlib import Path

DEFAULT_REPLACEMENTS = {
    "viscoflow": "WhisperFlow",
    "rajivan": "Rajiv Gandhi",
    "booster flow": "WhisperFlow",
    "restore flow": "WhisperFlow",
    "whisper flow": "WhisperFlow",
    "vista flow": "WhisperFlow",
}

# Evidence-based (see docs/BENCHMARKS.md "fuzzy vocabulary correction"):
# real mis-hearings of "Santosh" scored 0.80-0.857 against it; the closest
# false-positive candidates tried (common English words near our vocabulary
# terms) topped out at 0.600. 0.75 sits in the gap with margin both sides.
FUZZY_MATCH_THRESHOLD = 0.75
FUZZY_MATCH_MIN_WORD_LENGTH = 4  # shorter words make ratio too noisy to trust

_WORD = re.compile(r"[A-Za-z']+")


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


def apply_replacements(text: str, replacements: dict, edits: list = None) -> str:
    """Apply `replacements` to `text`: case-insensitive, whole-word, longest first.
    `edits`, if given, collects (before, after, offset) for each change."""
    if not text or not replacements:
        return text

    # Longest pattern first so multi-word phrases aren't shadowed by a
    # single word inside them.
    for wrong in sorted(replacements, key=len, reverse=True):
        right = replacements[wrong]
        pattern = r"\b" + re.escape(wrong) + r"\b"

        def replace(match, right=right):
            if edits is not None and match.group(0) != right:
                edits.append((match.group(0), right, match.start()))
            return right

        text = re.sub(pattern, replace, text, flags=re.IGNORECASE)

    return text


def fuzzy_correct(
    text: str,
    vocabulary: list,
    threshold: float = FUZZY_MATCH_THRESHOLD,
    min_word_length: int = FUZZY_MATCH_MIN_WORD_LENGTH,
    edits: list = None,
) -> str:
    """Catches NEW mis-hearings of critical terms that apply_replacements()
    hasn't seen before (exact-match can only fix mis-spellings already
    logged in replacements.txt). Scoped to single-word vocabulary entries
    only - fuzzy-matching whole phrases is a different, much riskier
    problem and isn't attempted here; the multi-word entries in
    vocabulary.txt (e.g. the university name) are skipped.

    Each word in `text` is compared to every single-word vocabulary term
    with difflib's ratio (character-level similarity, stdlib, no new
    dependency); if the best match clears `threshold`, the word is
    replaced. Words already exactly matching a term, or shorter than
    `min_word_length`, are left alone - both to avoid wasted work and
    to avoid short/common words producing misleadingly high ratios.
    """
    if not text:
        return text

    targets = [v for v in vocabulary if " " not in v]
    if not targets:
        return text

    def correct_word(match):
        word = match.group(0)
        if len(word) < min_word_length:
            return word

        word_lower = word.lower()
        best_target, best_ratio = None, 0.0
        matcher = SequenceMatcher(None, word_lower)
        for target in targets:
            target_lower = target.lower()
            if word_lower == target_lower:
                return word  # already correct
            matcher.set_seq2(target_lower)
            # quick_ratio() is an upper bound of ratio(): a target that can't
            # reach the threshold can't be chosen, so skip the full compare.
            if matcher.quick_ratio() < threshold:
                continue
            ratio = matcher.ratio()
            if ratio > best_ratio:
                best_target, best_ratio = target, ratio

        if best_ratio < threshold:
            return word
        if edits is not None:
            edits.append((word, best_target, match.start()))
        return best_target

    return _WORD.sub(correct_word, text)
