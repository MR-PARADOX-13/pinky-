#!/usr/bin/env python3
"""Diagnostic script to identify STT accuracy issues.

Usage:
    PYTHONPATH=. .venv/bin/python tests/manual/diagnose_stt.py

Records your speech and shows:
- Raw audio waveform
- VAD detection (what gets sent to STT)
- Multiple STT models side-by-side
- Accuracy metrics if reference text provided
"""

import sys
import os
import time
import json
from pathlib import Path

import numpy as np
from flow.audio.capture import AudioCapture
from flow.audio.vad import trim_silence
from flow.stt.faster_whisper import FasterWhisperSTT
from config import (
    INPUT_DEVICE, SAMPLE_RATE, CHANNELS, CHUNK_SIZE,
    MAX_RECORDING_SECONDS, VAD_THRESHOLD, VAD_SPEECH_PAD_MS,
)


def record_audio(duration=10):
    """Record audio from microphone."""
    print(f"🎤 Recording for {duration} seconds...")
    print(f"   Device: {INPUT_DEVICE or 'default'}")
    print(f"   Sample rate: {SAMPLE_RATE} Hz, Channels: {CHANNELS}")

    capture = AudioCapture(
        device=INPUT_DEVICE,
        sample_rate=SAMPLE_RATE,
        channels=CHANNELS,
        blocksize=CHUNK_SIZE,
        max_seconds=duration,
    )

    capture.start()
    time.sleep(duration)
    audio = capture.stop()

    if audio is None:
        print("❌ No audio captured!")
        return None

    print(f"✅ Captured {len(audio)} samples ({len(audio)/SAMPLE_RATE:.2f}s)")
    return audio


def analyze_audio(audio):
    """Check audio quality."""
    if audio is None:
        return

    print("\n📊 Audio Quality:")
    print(f"   RMS level: {np.sqrt(np.mean(audio**2)):.4f}")
    print(f"   Peak: {np.max(np.abs(audio)):.4f}")
    print(f"   Clipping: {'❌ YES' if np.max(np.abs(audio)) >= 0.99 else '✅ No'}")

    # Check for silence/noise
    low_energy = np.mean(np.abs(audio) < 0.01)
    print(f"   Silent frames: {low_energy*100:.1f}%")


def test_vad(audio):
    """Test VAD detection."""
    print(f"\n🔇 VAD Analysis (threshold={VAD_THRESHOLD}, pad={VAD_SPEECH_PAD_MS}ms):")

    trimmed = trim_silence(audio, threshold=VAD_THRESHOLD, pad_ms=VAD_SPEECH_PAD_MS)

    if trimmed is None:
        print("   ❌ No speech detected!")
        return None

    original_duration = len(audio) / SAMPLE_RATE
    trimmed_duration = len(trimmed) / SAMPLE_RATE
    reduction = (1 - len(trimmed)/len(audio)) * 100

    print(f"   Original: {original_duration:.2f}s")
    print(f"   Trimmed:  {trimmed_duration:.2f}s")
    print(f"   Removed:  {reduction:.1f}% silence")

    return trimmed


def test_models(audio, reference_text=None):
    """Test different STT models."""
    if audio is None:
        return

    models = [
        ("base", "base"),
        ("base", "base.en"),  # English-only base
        ("small", "small.en"),  # English-only small
    ]

    print(f"\n🔤 STT Models Comparison:")
    print("-" * 100)

    results = {}
    for name, model_id in models:
        try:
            print(f"\n  {model_id}...", end=" ", flush=True)
            start = time.time()

            stt = FasterWhisperSTT(model=model_id, language="en")
            text = stt.transcribe(audio)

            elapsed = time.time() - start
            rtf = elapsed / (len(audio) / SAMPLE_RATE)  # Real-time factor

            print(f"✅ ({elapsed:.1f}s, RTF={rtf:.2f}x)")
            print(f"     Text: {text}")

            results[model_id] = {
                "text": text,
                "time": elapsed,
                "rtf": rtf,
            }

            # WER if reference provided
            if reference_text:
                from flow.stt.wer import corpus_wer
                wer = corpus_wer(
                    [reference_text.split()],
                    [text.split()],
                )
                print(f"     WER:  {wer:.1f}%")
                results[model_id]["wer"] = wer

        except Exception as e:
            print(f"❌ Error: {e}")

    return results


def save_debug_wav(audio, path="debug_stt.wav"):
    """Save debug audio for inspection."""
    try:
        import soundfile as sf
        # Normalize to prevent clipping
        audio_normalized = audio / (np.max(np.abs(audio)) + 1e-7)
        sf.write(path, audio_normalized, SAMPLE_RATE)
        print(f"\n💾 Saved debug audio: {path}")
        return path
    except ImportError:
        print("   (soundfile not installed; skipping WAV save)")
        return None


def main():
    """Run diagnostics."""
    print("\n" + "="*100)
    print("🔍 Pinky STT Accuracy Diagnostics")
    print("="*100)

    # 1. Record
    audio = record_audio(duration=10)
    if audio is None:
        return 1

    # 2. Analyze raw audio
    analyze_audio(audio)

    # 3. Test VAD
    trimmed_audio = test_vad(audio)

    # 4. Test models (use trimmed for STT)
    test_audio = trimmed_audio if trimmed_audio is not None else audio

    print(f"\n📝 Enter reference text (if you have it) or press Enter to skip:")
    reference = input("   > ").strip()

    results = test_models(test_audio, reference if reference else None)

    # 5. Save debug WAV
    save_debug_wav(test_audio)

    # 6. Summary
    print("\n" + "="*100)
    print("📋 Summary:")
    print("-" * 100)

    if results:
        print("✅ All models tested successfully.")
        print("\n📊 Recommendations:")

        # Check if base.en is better than base
        if "base.en" in results and "base" in results:
            base_wer = results.get("base", {}).get("wer", float('inf'))
            baseen_wer = results.get("base.en", {}).get("wer", float('inf'))
            if baseen_wer < base_wer:
                print("   • Use base.en (English-only) instead of base (multilingual)")

        # Check if small improves accuracy
        if "small.en" in results:
            small_wer = results.get("small.en", {}).get("wer")
            if small_wer and small_wer < 15:
                print("   • small.en gives good accuracy; acceptable latency for your hardware")
            elif small_wer:
                print(f"   • small.en has {small_wer:.1f}% WER; might be overkill for your use case")

    print("\n✅ Next steps:")
    print("   1. Run this multiple times with different phrases to identify patterns")
    print("   2. If errors are mostly proper nouns, add custom vocabulary")
    print("   3. If errors are mostly phonetic similarity, upgrade to small.en model")
    print("   4. If VAD clips first/last words, increase VAD_SPEECH_PAD_MS in config.py")

    print("\n" + "="*100 + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
