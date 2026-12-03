# Roadmap

Only what's actually decided or deferred-with-a-reason goes here. See
`docs/PINKY_FLOW_ARCHITECTURE.md` for the full target design and
`docs/HARDWARE_COMPATIBILITY.md` for what's measured today.

## Deferred

### whisper.cpp + Vulkan backend (AMD, NVIDIA, and Intel GPUs)

Neither of the two backends in `flow/stt/backends/` today can touch an AMD
GPU: `ctranslate2` supports CUDA or CPU only, and OpenVINO's GPU plugin is
Intel-only. `whisper.cpp` with a Vulkan build can run on AMD, NVIDIA and
Intel GPUs through one implementation, so it's the most promising single
addition for broadening hardware coverage.

Deferred rather than built now because it's a different packaging surface
than every other backend here: a native build (or a prebuilt binary per
platform) instead of a pip-installable wheel, which is a real maintenance
cost (see `docs/ADDING_A_BACKEND.md`'s note on weighing heavy dependencies).
Someone with AMD or NVIDIA hardware to actually benchmark it against is the
right person to pick this up — see `docs/ADDING_A_BACKEND.md` for the
interface and `.github/ISSUE_TEMPLATE/hardware_report.md` if you want to
start by reporting what you have.

### Intel NPU backend

The scanner (`flow/hardware/scanner.py`) already detects the NPU device
node and whether OpenVINO's userspace driver sees it
(`HardwareProfile.npu`), and `docs/HARDWARE_COMPATIBILITY.md` §6 has the
manual driver-install steps (never run automatically — Pinky detects
hardware, it doesn't install drivers). No NPU backend exists yet because:

1. The reference machine doesn't have the NPU userspace driver installed,
   so there's nothing to benchmark against today.
2. OpenVINO GenAI's NPU support needs specific, statically-shaped models —
   not a drop-in change from the GPU/CPU path.

Once the driver is installed and verified on a real machine (by anyone,
not necessarily the reference one), an `openvino_npu` backend follows the
same pattern as `openvino_cpu`/`openvino_gpu` in
`flow/stt/backends/`.

## Not planned

- **Vosk as a default**: lower accuracy than Whisper-based models, no
  Telugu model upstream, no clear use case that `faster_whisper_cpu`
  (the universal baseline) doesn't already cover. Would only make sense
  as an explicitly-opted-into ultra-light fallback, not a default choice.
- **CUDA as a required dependency**: `faster_whisper_cuda` uses CUDA
  support already present in the `ctranslate2` wheel everyone installs
  anyway — it never adds a new required dependency, and never activates
  without a real CUDA device detected.
- **Phase 9, Smart Dictation (Mode 2)**: *superseded 2026-12-03* by the
  product brief: a local model stage is allowed only as an **optional**,
  off-by-default, `localhost`-only, guarded last stage of the Intelligence
  Engine, shipped only if it measurably beats the deterministic pipeline
  (`docs/INTELLIGENCE_ENGINE.md` §7). Flow never requires it. The original
  2026-11-28 decision read: explicitly rejected — no
  Ollama, no external API key, anywhere in the Flow dictation pipeline.
  This matches Pinky Flow's own principle #1
  (`docs/PINKY_FLOW_ARCHITECTURE.md` §1: "no network, no Ollama, no API
  key and no account"). Only Mode 1 (Instant/Basic, `flow/text/basic.py`)
  ships. `flow/text/smart.py` and the Mode 2 router are not built.
