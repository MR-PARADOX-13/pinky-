"""
Benchmark Pinky's offline STT on LibriSpeech (or any folder in its layout).

    .venv/bin/python -m benchmarks.stt_benchmark \
        --dataset ~/.cache/pinky-bench/librispeech/extracted/LibriSpeech/test-clean \
        --limit 200 --models base@auto base tiny.en base.en small.en large-v3-turbo

A model spec is NAME (English pinned) or NAME@auto (language auto-detected,
the pre-Phase-4 behaviour) or NAME@<code>. Each spec runs in its own process
so peak RAM is per model. Models must already be downloaded (no network).

Reports corpus WER, real-time factor (processing time / audio time; < 1 is
faster than real time), mean and p90 latency per utterance, load time and
peak RSS. Results are printed as a Markdown table and saved as JSON.
"""

import argparse
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def load_librispeech(root, limit):
    """Evenly spaced utterances across the sorted set, so every speaker is represented."""

    items = []

    for transcript in sorted(Path(root).expanduser().rglob("*.trans.txt")):
        for line in transcript.read_text().splitlines():
            utterance_id, text = line.split(" ", 1)
            items.append((str(transcript.parent / f"{utterance_id}.flac"), text))

    if not items:
        sys.exit(f"No LibriSpeech transcripts found under {root}")

    step = max(1, len(items) // limit)
    return items[::step][:limit]


def decode_audio(path):
    """Any file PyAV reads -> 16 kHz mono float32.

    Not faster_whisper.decode_audio: in 1.2.1 it passes `metadata_errors`, which the installed PyAV 19 rejects.
    """

    import av
    import numpy as np

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []

    with av.open(path) as container:
        for frame in container.decode(audio=0):
            chunks.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(frame))
        chunks.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(None))

    return np.concatenate(chunks).astype(np.float32) / 32768


def worker(spec, items_file, beam_size, cpu_threads):

    from flow.stt.faster_whisper import FasterWhisperSTT
    from flow.stt.wer import corpus_wer

    items = json.loads(Path(items_file).read_text())
    name, _, language = spec.partition("@")
    language = None if language == "auto" else (language or "en")

    started = time.perf_counter()
    stt = FasterWhisperSTT(
        model=name,
        language=language,
        beam_size=beam_size,
        cpu_threads=cpu_threads,
        local_files_only=True,
    )
    load_seconds = time.perf_counter() - started

    stt.transcribe(decode_audio(items[0][0]))  # warm-up, not timed

    latencies, audio_seconds, pairs, samples = [], 0.0, [], []

    for path, reference in items:
        audio = decode_audio(path)
        started = time.perf_counter()
        hypothesis = stt.transcribe(audio)
        latencies.append(time.perf_counter() - started)
        audio_seconds += len(audio) / 16000
        pairs.append((reference, hypothesis))
        if len(samples) < 3:
            samples.append({"ref": reference, "hyp": hypothesis})

    latencies.sort()

    print(json.dumps({
        "spec": spec,
        "wer": corpus_wer(pairs),
        "rtf": sum(latencies) / audio_seconds,
        "mean_latency_s": sum(latencies) / len(latencies),
        "p90_latency_s": latencies[int(0.9 * (len(latencies) - 1))],
        "load_s": load_seconds,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "utterances": len(items),
        "audio_minutes": audio_seconds / 60,
        "samples": samples,
        "pairs": pairs,
    }))


def main():

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--models", nargs="+", default=["base@auto", "base", "base.en"])
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--cpu-threads", type=int, default=0, help="0 = CTranslate2 default")
    parser.add_argument("--out", default="benchmarks/results/stt_results.json")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--items-file", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.worker:
        return worker(args.worker, args.items_file, args.beam_size, args.cpu_threads)

    items = load_librispeech(args.dataset, args.limit)

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(items, handle)
        items_file = handle.name

    results = []
    print("| Model | WER | RTF | Mean latency | p90 latency | Load | Peak RAM |")
    print("|---|---|---|---|---|---|---|")

    try:
        for spec in args.models:
            run = subprocess.run(
                [sys.executable, "-m", "benchmarks.stt_benchmark", "--dataset", args.dataset,
                 "--worker", spec, "--items-file", items_file,
                 "--beam-size", str(args.beam_size), "--cpu-threads", str(args.cpu_threads)],
                capture_output=True, text=True,
                env={**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"},
            )

            if run.returncode != 0:
                print(f"| {spec} | FAILED: {run.stderr.strip().splitlines()[-1]} |||||")
                continue

            result = json.loads(run.stdout.strip().splitlines()[-1])
            results.append(result)
            print(
                f"| {spec} | {result['wer'] * 100:.2f}% | {result['rtf']:.3f} | "
                f"{result['mean_latency_s']:.2f}s | {result['p90_latency_s']:.2f}s | "
                f"{result['load_s']:.1f}s | {result['peak_rss_mb']:.0f} MB |",
                flush=True,
            )
    finally:
        os.unlink(items_file)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "dataset": str(args.dataset),
        "utterances": len(items),
        "beam_size": args.beam_size,
        "cpu_threads": args.cpu_threads,
        "cpu": platform.processor() or platform.machine(),
        "python": platform.python_version(),
        "results": results,
    }, indent=2))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
