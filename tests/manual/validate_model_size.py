#!/usr/bin/env python3
"""
Compares WHISPER_MODEL sizes on your real voice: records ONE clip, then
transcribes it with base.en and small.en (both with the current
vocabulary/hotwords and replacement map applied, so this isolates the
effect of model size alone, not vocabulary). Reports load time and
inference time for each too, since small.en costs more of both.

Usage:
    PYTHONPATH=. .venv/bin/python tests/manual/validate_model_size.py [seconds]

Default recording length is 20s. Nothing is saved to disk.
"""

import sys
import time

from flow.audio.capture import AudioCapture
from flow.audio.vad import trim_silence
from flow.stt.faster_whisper import FasterWhisperSTT
from flow.vocabulary import load_vocabulary
from flow.replacements import load_replacements, apply_replacements
from config import (
    INPUT_DEVICE, SAMPLE_RATE, CHANNELS, CHUNK_SIZE,
    WHISPER_COMPUTE_TYPE, WHISPER_LANGUAGE, WHISPER_BEAM_SIZE,
    VOCABULARY_PATH, REPLACEMENTS_PATH,
)

MODELS = ["base.en", "small.en"]


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0

    print(f"\n🎤 Recording for {duration:.0f}s. Say the same sentence as before")
    print("   so this is a fair comparison with the base.en/small.en run.\n")
    print("   Starting in 2s...")
    time.sleep(2)

    capture = AudioCapture(
        device=INPUT_DEVICE, sample_rate=SAMPLE_RATE, channels=CHANNELS,
        blocksize=CHUNK_SIZE, max_seconds=duration,
    )
    capture.start()
    print("   Recording...")
    time.sleep(duration)
    audio = capture.stop()
    print(f"   Done ({capture.duration(audio):.1f}s captured)\n")

    audio = trim_silence(audio)
    if audio is None:
        print("❌ No speech detected. Try again, speaking louder/clearer.")
        return 1

    vocabulary = load_vocabulary(VOCABULARY_PATH)
    replacements = load_replacements(REPLACEMENTS_PATH)

    results = {}
    for model in MODELS:
        print("=" * 70)
        print(f"{model} (hotwords + replacements applied, same as production)")
        print("=" * 70)

        t0 = time.time()
        engine = FasterWhisperSTT(
            model=model, compute_type=WHISPER_COMPUTE_TYPE,
            language=WHISPER_LANGUAGE, beam_size=WHISPER_BEAM_SIZE,
            hotwords=vocabulary,
        )
        load_time = time.time() - t0

        t0 = time.time()
        text = engine.transcribe(audio)
        infer_time = time.time() - t0
        text = apply_replacements(text, replacements)

        print(f"load={load_time:.2f}s  infer={infer_time:.2f}s")
        print(text)
        print()

        results[model] = text

    print("=" * 70)
    if results["base.en"].strip() == results["small.en"].strip():
        print("No difference between base.en and small.en on this clip.")
        print("small.en isn't worth the extra load/inference time here -")
        print("stick with base.en.")
    else:
        print("Difference found. Read both transcripts above and judge for")
        print("yourself whether small.en is actually more accurate, not just")
        print("different - a bigger model isn't automatically better on every")
        print("phrase.")
    print("=" * 70 + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
