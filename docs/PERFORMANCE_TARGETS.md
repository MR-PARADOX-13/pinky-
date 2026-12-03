# Performance targets

Reference machine: ThinkPad E14 Gen 7, Intel Core Ultra 7 258V (Lunar Lake,
8 cores, Arc 140V iGPU, NPU), 32 GB RAM, Ubuntu 26.04, GNOME 50 Wayland, on AC
unless stated. Every "current" number is measured; anything not measured says
so. No acceleration is claimed without a row here.

## Targets

| Metric | Target | Current | Source / method |
|---|---|---|---|
| **Service idle CPU**, no model loaded | ≤ 0.5 % of one core | **0.17 %** | 30 s sample of `/proc/<pid>/stat`, 2026-12-03 |
| **Service idle RAM**, no model loaded | ≤ 150 MB | **117 MB** RSS | same sample |
| Service idle RAM, model loaded (after first dictation) | ≤ model + 250 MB | not measured idle; peak 608 MB (tiny.en) – 959 MB (base.en) | `BENCHMARKS.md` 2026-12-03 |
| Indicator CPU while idle (gnome-shell delta) | ~0 | within noise of disabled (0.4–0.7 %) | headless shell, 10 s windows |
| Indicator CPU while recording | ≤ 10 % of one core | ~9 % | same |
| Service cold start to D-Bus ready | ≤ 1.5 s | not measured | `systemctl start` → `GetAll` answers |
| Model load (first dictation) | ≤ 1.5 s (base.en) | 0.7–3.5 s (base) — varies with cache | `BENCHMARKS.md` |
| **Stop → text delivered**, 5 s utterance, base.en | ≤ 1.0 s | 0.67 s transcribe (+ delivery, not measured) | `BENCHMARKS.md` |
| Real-time factor, base.en, CPU | ≤ 0.15 | 0.107 (LibriSpeech, en pinned) – 0.27 (long clips) | `BENCHMARKS.md` |
| English WER, default model | ≤ 6 % on LibriSpeech test-clean | 5.27 % (base, en pinned) | `BENCHMARKS.md` |
| Intelligence Engine, light, 100 words | ≤ 5 ms | **3.3–3.9 ms** | `python -m benchmarks.text_engine`, 2026-12-03, median of 50, three runs |
| Intelligence Engine, smart, 100 words | ≤ 5 ms | 4.4–5.2 ms (borderline) | same |
| Intelligence Engine, 1,000 words | ≤ 20 ms | **28–46 ms — missed** | same; the guard's tokenising dominates. Next to optimise if it matters (a 1,000-word dictation is ~7 minutes of speech and seconds of recognition) |
| Optional LLM stage | ≤ 1.5 s or fall back | n/a | timeout enforced |
| Delivery reliability (portal paste lands exactly) | 100 % in supported apps | not measured | `TEXT_INSERTION_COMPATIBILITY.md` matrix |
| Energy per dictated minute (battery) | measured and published | not measured | `upower` energy-rate on battery, 10 × 1-min dictations vs idle baseline |
| Snap download size | ≤ 150 MB without models | unknown (not built) | `snap info` |

## Acceleration candidates (claims need a row above first)

| Path | Status | Next step |
|---|---|---|
| OpenVINO GenAI on Arc 140V GPU | 🔴 fails at inference (`iremote_tensor.hpp: Not Implemented`), falls back to CPU | Retry with the latest openvino-genai; report upstream |
| OpenVINO on the Lunar Lake NPU | ⬜ NPU userspace driver not installed | Install driver (manual, `HARDWARE_COMPATIBILITY.md` §6); Voxtype documents an OpenVINO NPU path |
| whisper.cpp + Vulkan (Intel/AMD) | ⬜ | Vocalinux and Voxtype ship it; Voxtype reports base.en ~35× realtime on an RX 6800 (their hardware, not ours) |
| Parakeet (CPU, sherpa-onnx / ONNX) | ⬜ | Handy calls it "CPU-optimized"; measure WER and RTF on the same clips |

## Benchmark protocol (to make comparisons fair)

- Same audio: the LibriSpeech test-clean subset already used, plus the 5.4 s,
  29.6 s and 106.7 s Kokoro clips in `BENCHMARKS.md`, plus 20 real microphone
  recordings (consented, kept local, not committed).
- Same machine state: AC power, performance profile recorded, background load
  noted, 3 runs, median reported.
- Competitors (Handy, Vocalinux, Voxtype) measured with the same model size
  and quantisation where they allow it, on this machine, and only through
  their documented CLI/API; results labelled with their version.
- Every number lands in `BENCHMARKS.md` with the command that produced it.
