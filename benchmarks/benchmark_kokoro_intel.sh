#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/hybrid-voice-agent"
source .kokoro-intel-venv/bin/activate

cat > benchmark_kokoro_intel.py <<'PY'
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from kokoro_intel.phonemizer import KokoroPhonemizer
from kokoro_intel.tokenizer import KokoroTokenizer
from kokoro_intel.engine import KokoroIntel


PROJECT = Path.home() / "hybrid-voice-agent"
MODEL = PROJECT / "models" / "kokoro-82m-int8-ov"


TESTS = [
    (
        "SHORT",
        "Hello, I am Pinky."
    ),
    (
        "MEDIUM",
        "Hello, I am Pinky. How can I help you today?"
    ),
    (
        "LONG",
        "Hello, I am Pinky. I am your personal AI voice assistant. "
        "I can answer questions, search the web, work with your files, "
        "and help you control your computer."
    ),
    (
        "CONVERSATIONAL",
        "That sounds interesting. I can help you with that. "
        "Let me think about it for a moment and give you the best answer."
    ),
    (
        "LONG_RESPONSE",
        "Pinky is running locally on your ThinkPad using the Intel Arc "
        "GPU. The language model handles reasoning while Kokoro generates "
        "the voice. The goal is to make the complete system fast enough "
        "to feel like a natural conversation."
    ),
]


def ms(seconds):
    return f"{seconds * 1000:.1f} ms"


def benchmark_engine(engine, name):

    phonemizer = engine.phonemizer
    tokenizer = engine.tokenizer

    print()
    print("=" * 78)
    print(f"DEVICE: {name}")
    print("=" * 78)

    # ---------------------------------------------------------
    # Warmup
    # ---------------------------------------------------------

    print()
    print("🔥 Warming up...")

    warm_start = time.perf_counter()

    engine.generate(
        "Hello Pinky.",
        speed=1.0,
    )

    warm_time = time.perf_counter() - warm_start

    print(f"Warmup: {warm_time:.3f}s")

    results = []

    # ---------------------------------------------------------
    # Tests
    # ---------------------------------------------------------

    for label, text in TESTS:

        print()
        print("-" * 78)
        print(label)
        print(text)

        # Phonemization
        t0 = time.perf_counter()

        phonemes = phonemizer.phonemize(text)

        phoneme_time = time.perf_counter() - t0

        # Tokenization
        t0 = time.perf_counter()

        tokens = tokenizer.encode(phonemes)

        token_time = time.perf_counter() - t0

        # Full generation
        t0 = time.perf_counter()

        waveform = engine.generate(
            text,
            speed=1.0,
        )

        generation_time = time.perf_counter() - t0

        duration = len(waveform) / engine.SAMPLE_RATE

        rtf = generation_time / duration if duration else 0

        print()
        print(f"Phonemes:       {len(phonemes)}")
        print(f"Tokens:         {len(tokens)}")
        print(f"Phonemization:  {ms(phoneme_time)}")
        print(f"Tokenization:   {ms(token_time)}")
        print(f"Generation:     {generation_time:.3f}s")
        print(f"Audio duration: {duration:.3f}s")
        print(f"RTF:            {rtf:.3f}")

        results.append(
            {
                "label": label,
                "duration": duration,
                "phonemization": phoneme_time,
                "tokenization": token_time,
                "generation": generation_time,
                "rtf": rtf,
            }
        )

    return results


def main():

    print()
    print("=" * 78)
    print("             PINKY KOKORO INTEL PERFORMANCE BENCHMARK")
    print("=" * 78)

    print()
    print("Model:", MODEL)

    # ---------------------------------------------------------
    # GPU
    # ---------------------------------------------------------

    print()
    print("🚀 Loading Intel GPU engine...")

    gpu_engine = KokoroIntel(
        model_dir=MODEL,
        voice="af_heart",
        device="GPU",
    )

    gpu_results = benchmark_engine(
        gpu_engine,
        "Intel Arc GPU",
    )

    # ---------------------------------------------------------
    # Summary
    # ---------------------------------------------------------

    print()
    print()
    print("=" * 78)
    print("                         GPU SUMMARY")
    print("=" * 78)

    print()
    print(
        f"{'TEST':<22}"
        f"{'AUDIO':>10}"
        f"{'GEN':>10}"
        f"{'RTF':>10}"
    )

    print("-" * 52)

    for r in gpu_results:
        print(
            f"{r['label']:<22}"
            f"{r['duration']:>10.2f}"
            f"{r['generation']:>10.2f}"
            f"{r['rtf']:>10.3f}"
        )

    avg_rtf = np.mean(
        [r["rtf"] for r in gpu_results]
    )

    avg_generation = np.mean(
        [r["generation"] for r in gpu_results]
    )

    print()
    print(f"Average generation: {avg_generation:.3f}s")
    print(f"Average RTF:        {avg_rtf:.3f}")

    print()
    print("=" * 78)
    print("✓ BENCHMARK COMPLETE")
    print("=" * 78)


if __name__ == "__main__":
    main()
PY

chmod +x benchmark_kokoro_intel.sh

python benchmark_kokoro_intel.py
