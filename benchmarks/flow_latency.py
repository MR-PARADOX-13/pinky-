"""Pinky Flow latency/RAM benchmark on the bundled speech fixture.

Each model runs in a fresh process so peak RSS is per model. Audio: the 5.4 s
English fixture, tiled with 0.5 s gaps into short / medium / long clips.
Measures the controller's real post-recording path (trim_silence -> STT ->
replacements -> format_basic), i.e. the delay between pressing stop and the
text being ready to deliver.

    .venv/bin/python benchmarks/flow_latency.py base.en small.en
    MODEL_DIR=/path/to/tiny.en .venv/bin/python benchmarks/flow_latency.py tiny.en
"""

import json
import os
import resource
import subprocess
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "speech_en.wav"
REPEATS = 3


def load_fixture():
    import numpy as np

    with wave.open(str(FIXTURE)) as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        return audio, w.getframerate()


def clips():
    import numpy as np

    audio, rate = load_fixture()
    gap = np.zeros(rate // 2, dtype=np.float32)
    tile = lambda n: np.concatenate([np.concatenate([audio, gap]) for _ in range(n)])  # noqa: E731
    return {"short": audio, "medium": tile(5), "long": tile(18)}, rate


def run_one(model: str) -> dict:
    sys.path.insert(0, str(ROOT))
    from flow.audio.vad import trim_silence
    from flow.hardware import scan
    from flow.stt.selector import STTSelector
    from flow.text.basic import format_basic

    t0 = time.perf_counter()
    selector = STTSelector(scan(), on_log=lambda _m: None)
    selector.select_and_load(os.environ.get("MODEL_DIR") or model,
                             config={"language": "en", "beam_size": 5, "compute_type": "int8", "local_files_only": True})
    load_s = time.perf_counter() - t0
    results = {"model": model, "backend": selector.backend.name, "load_s": round(load_s, 2), "clips": {}}
    data, rate = clips()
    for name, audio in data.items():
        times = []
        for _ in range(REPEATS):
            t = time.perf_counter()
            text = format_basic(selector.backend.transcribe(trim_silence(audio)))
            times.append(time.perf_counter() - t)
        seconds = len(audio) / rate
        best, median = min(times), sorted(times)[len(times) // 2]
        results["clips"][name] = {
            "audio_s": round(seconds, 1), "median_s": round(median, 2), "best_s": round(best, 2),
            "rtf": round(median / seconds, 3), "words": len(text.split()),
        }
    results["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    return results


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        print(json.dumps(run_one(sys.argv[2])))
        return
    for model in sys.argv[1:] or ["base.en"]:
        out = subprocess.run([sys.executable, __file__, "--one", model], capture_output=True, text=True, env=os.environ)
        if out.returncode:
            print(f"{model}: failed\n{out.stderr[-800:]}")
            continue
        r = json.loads(out.stdout.strip().splitlines()[-1])
        for name, c in r["clips"].items():
            print(f"| {r['model']} | {r['backend']} | {name} ({c['audio_s']} s) | {r['load_s']} s | "
                  f"{c['median_s']} s | {c['rtf']} | {r['peak_rss_mb']} MB |")


if __name__ == "__main__":
    main()
