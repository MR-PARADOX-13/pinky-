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

Network was fast in this session (341 MB of OpenVINO models downloaded in under 2 minutes, see below), so this run may no longer be blocked — worth retrying.

## OpenVINO GenAI WhisperPipeline — 2026-11-28

**Scope note:** this is a single-clip smoke test (`tests/fixtures/speech_en.wav`, 5.4 s), not the 200-clip LibriSpeech run above. It answers "does the backend work and is it worth pursuing further," not a statistically solid WER comparison. Script: `tests/manual/benchmark_stt.py`.

Method: pre-converted, pre-quantized `OpenVINO/whisper-{base,small}.en-int8-ov` (Apache-2.0, Hugging Face), loaded via `openvino_genai.WhisperPipeline` 2026.4.1.0, `openvino` 2026.4.1. `hotwords="Pinky"` set on every run to confirm vocabulary biasing works identically to faster-whisper's. Compared against `flow.stt.faster_whisper.FasterWhisperSTT` (CTranslate2, int8, CPU) as the existing baseline.

| Backend | Model | Device requested | Device used | Load | Infer | WER |
|---|---|---|---|---|---|---|
| faster-whisper | base.en | CPU | CPU | 1.45 s | 0.81 s | 0.0% |
| faster-whisper | small.en | CPU | CPU | 1.38 s | 1.95 s | 0.0% |
| OpenVINO GenAI | base.en | CPU | CPU | 0.81 s | 1.30 s | 0.0% |
| OpenVINO GenAI | small.en | CPU | CPU | 1.37 s | 2.72 s | 0.0% |
| OpenVINO GenAI | base.en | **GPU** | CPU (fallback) | 1.60 s | 2.83 s | 0.0% |

**Findings:**

1. **GPU inference fails at runtime on this machine's stack**, not at model load/compile: `Exception from .../iremote_tensor.hpp:32: Not Implemented`. Isolated the cause: plain OpenVINO `Core.compile_model()` on `GPU` with a minimal hand-built model runs correctly (verified separately), so the Arc 140V iGPU and its OpenCL driver are fine — the failure is specific to `openvino_genai.WhisperPipeline`'s internal tensor handling against this GPU plugin version. Worth an upstream issue against `openvino.genai`, not something to patch in this repo.
2. **OpenVINO CPU is slower than faster-whisper CPU for the same model size** — 1.3s vs 0.81s for base.en, 2.72s vs 1.95s for small.en on this one clip. No speed advantage found anywhere in this test.
3. **`hotwords` (vocabulary) works identically on both backends** — confirmed via the API docstring and a live call; this was the one precondition that could have ruled OpenVINO out immediately.
4. **Decision: faster-whisper remains the default.** OpenVINO offers no accuracy or speed benefit on this hardware/software combination right now (GPU doesn't work, CPU is slower). `flow/stt/openvino_whisper.py` is kept as an available, tested, opt-in backend — not wired into `FlowController` — in case a future `openvino_genai` release fixes the GPU path, or another user's hardware behaves differently. Re-benchmark before ever making it default.
5. A real bug surfaced during testing, unrelated to performance: `huggingface_hub.snapshot_download` silently dropped `small.en`'s decoder `.bin` file (20/21 files reported "complete"; the model failed to load with "Empty weights data"). Fixed by re-fetching the single missing file. Anyone pulling these models should verify file counts/sizes before trusting a "100%" download bar.

## Dictation latency and RAM per model — 2026-12-03

What a user waits for after pressing stop: `trim_silence` → faster-whisper →
`format_basic`, measured by `benchmarks/flow_latency.py` (fresh process per
model, median of 3 runs).

- **Machine:** ThinkPad E14 Gen 7, Intel Core Ultra 7 258V, 32 GB RAM, Ubuntu 26.04, on AC power, desktop session running (load average ~1.0 at start).
- **Engine:** faster-whisper 1.2.1 on CPU (`faster_whisper_cpu`, int8, beam 5, language en). The selector chose CPU itself; no GPU/NPU was used.
- **Audio:** `tests/fixtures/speech_en.wav` (5.4 s, synthetic Kokoro voice) and that clip tiled with 0.5 s gaps (29.6 s, 106.7 s). Repeated text is not representative of real speech, so treat medium/long as an upper-bound shape, not exact numbers.

| Model | Load | 5.4 s clip | RTF | 29.6 s clip | RTF | 106.7 s clip | RTF | Peak RSS |
|---|---|---|---|---|---|---|---|---|
| tiny.en | 0.52 s | 0.48 s | 0.089 | 4.51 s | 0.152 | 17.27 s | 0.162 | 608 MB |
| base.en | 3.49 s | 0.67 s | 0.124 | 8.08 s | 0.273 | 28.29 s | 0.265 | 959 MB |
| small.en | 8.74 s | 1.86 s | 0.344 | 19.90 s | 0.672 | 77.79 s | 0.729 | 1822 MB |

"Load" is the first load in a fresh process (includes importing ctranslate2), paid once per service start on the first dictation.

**Decision taken from this:** `recommend_model_size()` no longer counts an Intel GPU as an accelerator. This laptop now gets `base.en` recommended instead of `small.en`.

Not measured yet: real speech from a microphone, idle CPU/RAM of the service over a long session, snap package size, OpenVINO and CUDA engines.

Reproduce:

```bash
.venv/bin/python benchmarks/flow_latency.py base.en small.en      # models in the HF cache
MODEL_DIR=/path/to/models/tiny.en .venv/bin/python benchmarks/flow_latency.py tiny.en
```

## Intelligence Engine latency — 2026-12-03

Command: `python -m benchmarks.text_engine` (median of 50 runs, 5 for 1,000 words, after a warm-up; each run gets different text so the guard's token cache cannot help). Default replacements and vocabulary, spoken punctuation on. Same laptop as above, on AC.

| Mode | 20 words | 100 words | 1,000 words |
|---|---|---|---|
| raw | < 0.01 ms | < 0.01 ms | < 0.01 ms |
| light | 1.0 ms | 3.3–3.9 ms | 28–37 ms |
| smart | 1.1–1.4 ms | 4.4–5.2 ms | 40–46 ms |

Ranges are three separate runs. Before two optimisations (a token cache in the guard, and skipping fuzzy-match targets whose `quick_ratio()` upper bound is below the threshold) light took 7.6–8.7 ms per 100 words. For comparison, the old fixed chain (replacements → fuzzy → `format_basic`) took 2.7 ms per 100 words before the fuzzy prefilter.

### Stage 3B update — smart stages and settings

Same command and machine. Smart now runs every feature (spoken punctuation, fillers, corrections, scratch that, false starts, lists, sentence capitals).

| Mode | 20 words | 100 words | 1,000 words |
|---|---|---|---|
| raw | 0.01 ms | 0.04–0.05 ms | 0.4 ms |
| light | 0.7–0.8 ms | 2.6–2.9 ms | 21–26 ms |
| smart | 1.3–1.5 ms | 4.7–5.3 ms | 41–47 ms |

Before two fixes in this stage, smart took 6.0–6.8 ms per 100 words: list and "scratch that" detection was recomputed once per edit by the guard (now cached per text), and the code-symbol protected-span pattern was tried at every character (now anchored to token starts; protected text is also split once per text). Raw now includes its guard check (it reported "< 0.01 ms" before because unchanged text skips the guard).
