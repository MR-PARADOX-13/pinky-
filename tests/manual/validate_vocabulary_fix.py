#!/usr/bin/env python3
"""
Validates the vocabulary/replacement fix against your real voice: records
ONE clip, then transcribes it twice - once exactly as it would have
behaved before this fix (no hotwords, no replacement map), once with the
current pipeline (config.py's vocabulary + replacements) - so you can see
the before/after side by side on the same audio.

Usage:
    PYTHONPATH=. .venv/bin/python tests/manual/validate_vocabulary_fix.py [seconds]

Default recording length is 20s - long enough for the "Hi Pinky, I am
Santosh..." sentence from the original bug report. Nothing is saved to disk.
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
    WHISPER_MODEL, WHISPER_COMPUTE_TYPE, WHISPER_LANGUAGE, WHISPER_BEAM_SIZE,
    VOCABULARY_PATH, REPLACEMENTS_PATH,
)


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0

    print(f"\n🎤 Recording for {duration:.0f}s. Say the sentence that gave you")
    print('   trouble before, e.g.: "Hi Pinky, I am Santosh, I am currently')
    print('   studying in Rajiv Gandhi University of Knowledge Technologies.')
    print('   I am building Pinky as an alternative for WhisperFlow for the')
    print('   Linux based environment."\n')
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

    print("Loading Whisper...")
    engine = FasterWhisperSTT(
        model=WHISPER_MODEL, compute_type=WHISPER_COMPUTE_TYPE,
        language=WHISPER_LANGUAGE, beam_size=WHISPER_BEAM_SIZE,
    )

    print("\n" + "=" * 70)
    print("BEFORE (no custom vocabulary, no replacement map):")
    print("=" * 70)
    before = engine.transcribe(audio, hotwords=None)
    print(before)

    vocabulary = load_vocabulary(VOCABULARY_PATH)
    replacements = load_replacements(REPLACEMENTS_PATH)

    print("\n" + "=" * 70)
    print(f"AFTER (hotwords={vocabulary!r}, {len(replacements)} replacement rule(s)):")
    print("=" * 70)
    after = engine.transcribe(audio, hotwords=vocabulary)
    after = apply_replacements(after, replacements)
    print(after)

    print("\n" + "=" * 70)
    if before.strip() == after.strip():
        print("No difference on this clip. Either the fix didn't trigger on")
        print("anything you said, or this particular utterance had no errors")
        print("to fix. Try saying a name/term from vocabulary.txt clearly.")
    else:
        print("Difference found - the fix changed the output. Check above")
        print("whether AFTER is actually more correct than BEFORE.")
    print("=" * 70 + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
