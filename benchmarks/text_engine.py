"""Intelligence Engine latency per mode and transcript length.

    python -m benchmarks.text_engine

Median of 50 runs (5 for the long transcript) after one warm-up, per
docs/PERFORMANCE_TARGETS.md (target: <= 5 ms per 100 words).
"""

import statistics
import time

from flow.replacements import DEFAULT_REPLACEMENTS
from flow.text.engine import TextEngine
from flow.vocabulary import DEFAULT_VOCABULARY

SENTENCE = "um so the the meeting with Santosh is at 2 actually 3 pm and we do not need the old config.toml file"  # 20 words
LENGTHS = {"short (20 words)": 1, "medium (100 words)": 5, "long (1,000 words)": 50}


def measure(engine, text, runs):
    engine.process(text)
    times = []
    for run in range(runs):
        unique = f"{text} take {run}"  # new text each run: no help from the guard's token cache
        started = time.perf_counter()
        engine.process(unique)
        times.append((time.perf_counter() - started) * 1000)
    return statistics.median(times)


def _fmt(ms):
    return "< 0.01 ms" if ms < 0.01 else f"{ms:.2f} ms"


def main():
    print("| Mode | " + " | ".join(LENGTHS) + " |")
    print("|---|" + "---|" * len(LENGTHS))
    for mode in ("raw", "light", "smart"):
        engine = TextEngine(
            mode=mode, replacements=DEFAULT_REPLACEMENTS, vocabulary=DEFAULT_VOCABULARY,
            fuzzy_threshold=0.75, spoken_punctuation=True,
        )
        cells = [_fmt(measure(engine, ' '.join([SENTENCE] * n), 5 if n > 5 else 50)) for n in LENGTHS.values()]
        print(f"| {mode} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
