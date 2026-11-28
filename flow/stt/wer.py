"""Word error rate for STT benchmarks and tests."""

import re

# shortcut: plain lowercase/punctuation normaliser, not Whisper's full English normaliser; numbers
# ("20" vs "twenty") and spellings ("Mr." vs "mister") count as errors. Same for every model, so the
# ranking holds; absolute WER reads slightly high. Upgrade if comparing with published WER figures.
_STRIP = re.compile(r"[^a-z0-9' ]+")


def normalize(text):
    text = text.lower().replace("-", " ")
    text = _STRIP.sub(" ", text)
    text = re.sub(r"(?<![a-z])'|'(?![a-z])", " ", text)  # quotes, but keep don't / it's
    return text.split()


def edit_distance(reference, hypothesis):
    """Word-level Levenshtein distance (substitutions + deletions + insertions)."""

    previous = list(range(len(hypothesis) + 1))

    for i, ref_word in enumerate(reference, 1):
        current = [i]
        for j, hyp_word in enumerate(hypothesis, 1):
            current.append(min(
                previous[j] + 1,                            # deletion
                current[j - 1] + 1,                         # insertion
                previous[j - 1] + (ref_word != hyp_word),   # substitution / match
            ))
        previous = current

    return previous[-1]


def corpus_wer(pairs):
    """WER over (reference, hypothesis) text pairs: total edits / total reference words."""

    edits = words = 0

    for reference, hypothesis in pairs:
        ref = normalize(reference)
        edits += edit_distance(ref, normalize(hypothesis))
        words += len(ref)

    return edits / words if words else 0.0
