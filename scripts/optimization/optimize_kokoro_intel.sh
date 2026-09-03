#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/hybrid-voice-agent"
source .kokoro-intel-venv/bin/activate

echo "============================================================"
echo "      PINKY — KOKORO INTEL GPU PERFORMANCE LAB"
echo "============================================================"

cat > optimize_kokoro_intel.py <<'PY'
import gc
import time
from pathlib import Path

import numpy as np

from kokoro_intel import KokoroIntel


PROJECT = Path.home() / "hybrid-voice-agent"
MODEL = PROJECT / "models" / "kokoro-82m-int8-ov"


TESTS = [
    ("SHORT", "Hello, I am Pinky."),
    ("SHORT_2", "How can I help you?"),
    ("MEDIUM", "I am your personal AI voice assistant."),
    ("MEDIUM_2", "I am running locally on your Intel Arc GPU."),
    (
        "LONG",
        "I can answer questions and help you with your "
        "computer and your projects."
    ),
    (
        "LONG_2",
        "This is a longer sentence designed to test "
        "how efficiently Kokoro generates speech."
    ),
]


def run_test(engine, label, text, runs=3):

    print()
    print("-" * 76)
    print(label)
    print(text)

    # Warmup
    engine.generate(text)

    measurements = []

    for i in range(runs):

        gc.collect()

        start = time.perf_counter()

        waveform, stats = engine.generate(
            text,
            return_stats=True,
        )

        elapsed = time.perf_counter() - start

        duration = len(waveform) / engine.SAMPLE_RATE

        measurements.append(
            {
                "elapsed": elapsed,
                "inference": stats["inference"],
                "duration": duration,
            }
        )

        print(
            f"Run {i + 1}: "
            f"{elapsed:.3f}s total | "
            f"{stats['inference']:.3f}s inference | "
            f"{duration:.3f}s audio | "
            f"RTF {stats['inference']/duration:.3f}"
        )

    best = min(measurements, key=lambda x: x["inference"])

    avg = np.mean(
        [x["inference"] for x in measurements]
    )

    print()
    print(
        f"Best inference: {best['inference']:.3f}s"
    )
    print(
        f"Average inference: {avg:.3f}s"
    )

    return {
        "label": label,
        "best": best["inference"],
        "average": avg,
        "duration": best["duration"],
    }


def main():

    print()
    print("Model:", MODEL)
    print()

    print("🚀 Loading persistent Intel GPU engine...")

    start = time.perf_counter()

    engine = KokoroIntel(
        model_dir=MODEL,
        voice="af_heart",
        device="GPU",
    )

    load_time = time.perf_counter() - start

    print(
        f"✓ Engine ready in {load_time:.3f}s"
    )

    results = []

    # --------------------------------------------------------
    # Phase 1: repeated identical text
    # --------------------------------------------------------

    print()
    print("=" * 76)
    print("PHASE 1 — REPEATED IDENTICAL TEXT")
    print("=" * 76)

    identical = (
        "Hello, I am Pinky. "
        "How can I help you today?"
    )

    for i in range(5):

        start = time.perf_counter()

        waveform, stats = engine.generate(
            identical,
            return_stats=True,
        )

        elapsed = time.perf_counter() - start

        duration = len(waveform) / engine.SAMPLE_RATE

        print(
            f"Run {i + 1}: "
            f"{elapsed:.3f}s | "
            f"{duration:.3f}s audio | "
            f"RTF {stats['inference']/duration:.3f}"
        )

    # --------------------------------------------------------
    # Phase 2: different sentences
    # --------------------------------------------------------

    print()
    print("=" * 76)
    print("PHASE 2 — DIFFERENT TEXT")
    print("=" * 76)

    for label, text in TESTS:

        result = run_test(
            engine,
            label,
            text,
            runs=3,
        )

        results.append(result)

    # --------------------------------------------------------
    # Phase 3: increasing length
    # --------------------------------------------------------

    print()
    print("=" * 76)
    print("PHASE 3 — TEXT LENGTH SCALING")
    print("=" * 76)

    base = (
        "Pinky is running on the Intel Arc GPU "
        "and generating natural speech locally."
    )

    for multiplier in [1, 2, 3, 5]:

        text = " ".join(
            [base] * multiplier
        )

        start = time.perf_counter()

        waveform, stats = engine.generate(
            text,
            return_stats=True,
        )

        elapsed = time.perf_counter() - start

        duration = len(waveform) / engine.SAMPLE_RATE

        print(
            f"{multiplier}x text: "
            f"{len(text)} chars | "
            f"{duration:.2f}s audio | "
            f"{stats['inference']:.3f}s inference | "
            f"RTF {stats['inference']/duration:.3f}"
        )

    # --------------------------------------------------------
    # Phase 4: speed
    # --------------------------------------------------------

    print()
    print("=" * 76)
    print("PHASE 4 — SPEECH SPEED")
    print("=" * 76)

    speed_text = (
        "Hello, I am Pinky. "
        "I can speak naturally using Kokoro."
    )

    for speed in [0.8, 1.0, 1.2, 1.4]:

        start = time.perf_counter()

        waveform, stats = engine.generate(
            speed_text,
            speed=speed,
            return_stats=True,
        )

        elapsed = time.perf_counter() - start

        duration = len(waveform) / engine.SAMPLE_RATE

        print(
            f"Speed {speed:.1f}: "
            f"{elapsed:.3f}s | "
            f"{duration:.3f}s audio | "
            f"RTF {stats['inference']/duration:.3f}"
        )

    # --------------------------------------------------------
    # Final summary
    # --------------------------------------------------------

    print()
    print()
    print("=" * 76)
    print("                         FINAL REPORT")
    print("=" * 76)

    print()
    print(
        f"{'TEST':<18}"
        f"{'AUDIO':>10}"
        f"{'BEST':>10}"
        f"{'RTF':>10}"
    )

    print("-" * 50)

    for result in results:

        rtf = (
            result["best"]
            / result["duration"]
        )

        print(
            f"{result['label']:<18}"
            f"{result['duration']:>10.2f}"
            f"{result['best']:>10.2f}"
            f"{rtf:>10.3f}"
        )

    print()
    print("INTERPRETATION")
    print("-" * 76)
    print(
        "If repeated identical text becomes much faster, "
        "GPU/model execution has warmup/cache effects."
    )
    print(
        "If different text remains slow, the inference graph "
        "or dynamic-shape execution is the bottleneck."
    )
    print(
        "If long text has much better RTF than short text, "
        "there is a large fixed per-request overhead."
    )
    print(
        "If speed changes audio duration but not inference time, "
        "the decoder has a fixed computational cost."
    )

    print()
    print("=" * 76)
    print("✓ KOKORO PERFORMANCE LAB COMPLETE")
    print("=" * 76)


if __name__ == "__main__":
    main()
PY

python optimize_kokoro_intel.py
