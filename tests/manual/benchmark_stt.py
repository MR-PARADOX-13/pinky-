#!/usr/bin/env python3
"""
Benchmark: faster-whisper (CPU) vs OpenVINO GenAI WhisperPipeline (CPU, GPU)
on the fixed test fixture. Reports WER, latency, device actually used.

Requires: models/whisper-base.en-int8-ov and models/whisper-small.en-int8-ov
(download with huggingface_hub.snapshot_download, see docs/BENCHMARKS.md).

Usage:
    PYTHONPATH=. .venv/bin/python tests/manual/benchmark_stt.py
"""

import time
import wave

import numpy as np

from flow.stt.wer import corpus_wer
from flow.stt.faster_whisper import FasterWhisperSTT
from flow.stt.openvino_whisper import OpenVINOWhisperSTT

REFERENCE = "Pinky is listening, so please speak clearly. The final words must never be cut off."


def load_fixture():
    with wave.open("tests/fixtures/speech_en.wav") as wav:
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16)
    return pcm.astype(np.float32) / 32768


def run(label, load_fn, audio):
    try:
        t0 = time.time()
        stt = load_fn()
        t_load = time.time() - t0

        t0 = time.time()
        text = stt.transcribe(audio)
        t_infer = time.time() - t0

        wer = corpus_wer([(REFERENCE, text)]) * 100
        device = getattr(stt, "device_used", "CPU")
        print(f"{label:38s} load={t_load:5.2f}s  infer={t_infer:5.2f}s  device={device:4s}  WER={wer:5.1f}%")
        print(f"{'':38s} -> {text}")
    except Exception as e:
        print(f"{label:38s} FAILED: {e}")
    print()


def main():
    audio = load_fixture()
    print(f"Reference: {REFERENCE}\n")

    run(
        "faster-whisper CPU base.en",
        lambda: FasterWhisperSTT(model="base.en", language="en", beam_size=5, hotwords="Pinky"),
        audio,
    )
    run(
        "faster-whisper CPU small.en",
        lambda: FasterWhisperSTT(model="small.en", language="en", beam_size=5, hotwords="Pinky"),
        audio,
    )
    run(
        "openvino CPU base.en",
        lambda: OpenVINOWhisperSTT("models/whisper-base.en-int8-ov", device="CPU", beam_size=5, hotwords="Pinky"),
        audio,
    )
    run(
        "openvino CPU small.en",
        lambda: OpenVINOWhisperSTT("models/whisper-small.en-int8-ov", device="CPU", beam_size=5, hotwords="Pinky"),
        audio,
    )
    run(
        "openvino GPU base.en (expect CPU fallback)",
        lambda: OpenVINOWhisperSTT("models/whisper-base.en-int8-ov", device="GPU", beam_size=5, hotwords="Pinky"),
        audio,
    )


if __name__ == "__main__":
    main()
