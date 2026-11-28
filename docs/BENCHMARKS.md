# STT Benchmarks

All figures were measured on the development machine (HARDWARE_COMPATIBILITY.md §1) with `benchmarks/stt_benchmark.py`. Nothing here is estimated.

Method:
- faster-whisper 1.2.1, CPU int8, beam 5, VAD filter on, CTranslate2 default threads.
- Each model runs in its own process. Peak RAM is the whole process, about 230 MB of which is Python plus libraries.
- WER uses a simple lowercase/punctuation normaliser (see `flow/stt/wer.py`). Number and abbreviation formatting counts as errors, so absolute WER reads slightly high. The ranking between models is unaffected.
- RTF = processing time ÷ audio duration; < 1 means faster than real time.

## Dataset

LibriSpeech **test-clean** (CC BY 4.0, OpenSLR SLR12), read audiobook English.
- The download was cut off at 84% by a slow connection, so the benchmark uses the 2,140 complete clips (34 of 40 speakers). Incomplete chapters were removed.
- Each run samples 200 clips evenly across the sorted set: 3,986 words, ≈ 26 min of audio.
- Location: `~/.cache/pinky-bench/librispeech/extracted/LibriSpeech/test-clean` (outside the repo).

## Results — 2026-11-27, 200 clips

| Model | Language | WER | RTF | Mean latency / clip | p90 latency | Load | Peak RAM |
|---|---|---|---|---|---|---|---|
| base | auto-detect (old behaviour) | 5.27% | 0.176 | 1.28 s | 1.49 s | 0.7 s | 490 MB |
| base | **en pinned** (new default) | 5.27% | 0.107 | 0.78 s | 0.98 s | 0.7 s | 489 MB |

Findings:
- Pinning English costs nothing in accuracy on these ~8 s clips and cuts latency **39%**, because it skips the detection pass. Short dictation clips are where auto-detect also picks wrong languages. That needs short-clip data to quantify.
- Of `base`'s 210 word errors: 162 substitutions, 29 deletions, 19 insertions.
- About 19 (9%) are only number/title formatting ("thirty"→"30", "mister"→"mr"). That's Phase 5's job.
- The rest are real recognition errors, e.g. "Timaeus approves" → "to me, as a proofs" and "Missus Neverbend" → "Miss has never been". Model size is the fix for those.

## Pending (blocked on downloads)

`tiny.en`, `base.en`, `distil-small.en`, `small.en`, `large-v3-turbo` (≈ 2.6 GB). The network measured 2–6 KB/s from Hugging Face, PyPI and Ubuntu, so the runs are deferred. Re-run with:

    .venv/bin/python -m benchmarks.stt_benchmark \
        --dataset ~/.cache/pinky-bench/librispeech/extracted/LibriSpeech/test-clean \
        --limit 200 --models base tiny.en base.en distil-small.en small.en large-v3-turbo
