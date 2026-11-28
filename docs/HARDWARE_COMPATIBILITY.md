# Hardware Compatibility

Everything in §1 was **measured on this machine on 2026-11-27**. Everything else is a plan or a hypothesis to be benchmarked. No performance figures are claimed yet.

## 1. Measured: development machine

| Item | Observed |
|------|----------|
| Machine | ThinkPad E14 Gen 7 |
| CPU | Intel Core Ultra 7 258V, 8 threads |
| RAM | 30 GiB (≈25 GiB available at audit time) |
| OS | Ubuntu 26.04 LTS |
| Session | GNOME Shell 50.1, **Wayland** (`XDG_SESSION_TYPE=wayland`) |
| Audio | PipeWire 1.6.2; `pipewire`, `pipewire-pulse`, `wireplumber` user services active |
| iGPU | Lunar Lake Intel Arc 130V/140V, kernel driver `xe`, `/dev/dri/renderD128` |
| NPU | Lunar Lake NPU, kernel driver `intel_vpu` loaded, `/dev/accel/accel0` present |
| GPU runtime | `intel-opencl-icd 26.05`, `libze1 1.28.2` (Level Zero loader) |
| NPU runtime | **Not installed**: no `intel-level-zero-npu` / `intel-driver-compiler-npu` |
| OpenVINO devices | OpenVINO 2026.3.1 reports **`CPU`** (Core Ultra 7 258V) and **`GPU`** (Intel Arc iGPU). **No `NPU`.** |
| Groups | User is in `input` and `ollama`, not `render` (device access granted by ACL `+`) |
| Tools present | wl-copy, wl-paste, xclip, xdotool, ydotool, wtype, ollama (no models pulled), snap 2.78. **No snapcraft.** |
| Cached models | faster-whisper-base, Kokoro-82M-int8-ov, gemma-4-e4b GGUF, parakeet-0.6b (English) |

Conclusion: **CPU and GPU inference are possible now. The NPU isn't usable until the Intel NPU user-space driver is installed.** That's a user-level package choice. Pinky must detect it, not install it, and must not touch drivers.

## 2. Backend matrix (to be verified in Phase 4 / 11)

| Backend | CPU | Intel GPU | Intel NPU | Notes |
|---------|-----|-----------|-----------|-------|
| faster-whisper (CTranslate2) | ✅ int8 | ❌ (CUDA only) | ❌ | Already used by Pinky. Bundles Silero VAD. Proven, pip-installable, ships wheels. **Default — see below.** |
| OpenVINO GenAI `WhisperPipeline` | ✅ (slower than faster-whisper) | ❌ **measured 2026-11-28, not expected** | Not tested (no NPU driver) | `openvino-genai` 2026.4.1.0: GPU inference throws `iremote_tensor.hpp: Not Implemented` on this Arc 140V iGPU — compiles fine, fails at `generate()`. Plain OpenVINO GPU compute works, so this is a WhisperPipeline-specific gap, not a driver issue. CPU path works but is 1.3–1.6x slower than faster-whisper for the same model size. `hotwords`/vocabulary confirmed working. Kept as opt-in backend (`flow/stt/openvino_whisper.py`), not wired in by default. Full results: `docs/BENCHMARKS.md`. |
| whisper.cpp | ✅ | ⚠️ Vulkan/SYCL builds | ❌ | Needs native build or binary; another packaging surface. Benchmark only. |
| Vosk | ✅ | ❌ | ❌ | Tiny and fast, low accuracy, **no Telugu model upstream**. Optional ultra-light English fallback only. |

## 3. Fallback policy

```
requested NPU  → NPU in ov.Core().available_devices AND model marked npu_ok AND compile succeeds
               → else GPU → else CPU
requested GPU  → GPU available AND compile succeeds → else CPU
any runtime inference error on accelerator → log, mark device bad for session, retry once on CPU
```
CPU via faster-whisper is always the last resort and must always work.

## 4. Benchmarks to run (Phase 4 and Phase 11)

The fixed test set is short and long English clips, Telugu clips, code-mixed Telugu-English, and a clip with technical terms and numbers. Measure:

- Cold load time and warm first-token latency.
- Real-time factor (processing time ÷ audio duration).
- Peak RSS and idle RSS.
- CPU % during inference.
- WER (word error rate) and CER (character error rate) against reference transcripts, computed with `jiwer`.

Models: `tiny`, `base`, `small`, `large-v3-turbo` (faster-whisper int8) vs the OpenVINO int8 equivalents on CPU and GPU.

Results go in `docs/BENCHMARKS.md` with the exact commit, model, device and driver versions. Nothing gets claimed without a row in that table.

## 5. Other target machines

| Class | Expected path |
|-------|---------------|
| Any x86-64 without Intel GPU | faster-whisper CPU int8 |
| Older Intel iGPU (Iris Xe) | OpenVINO GPU likely, must be benchmarked |
| AMD / NVIDIA | CPU only in v1 (no CUDA requirement by design) |
| ARM64 (Raspberry Pi etc.) | faster-whisper CPU `tiny`/`base`. Snap arm64 build is a later decision. |
| Low RAM (≤8 GB) | `base` or `small` only. Smart Cleanup disabled by default. |

## 6. Enabling the Intel NPU (manual, optional — for benchmarking)

Pinky never installs drivers. These are steps **you** run if you want NPU benchmarks in Phase 11. I haven't run them on this machine.

What's already in place:
- The kernel driver `intel_vpu` is loaded and `/dev/accel/accel0` exists.
- The Level Zero loader `libze1` is installed.

Missing: Intel's NPU user-space driver. It isn't in the Ubuntu 26.04 archive (`apt-cache` finds no `intel-level-zero-npu`).

1. Open <https://github.com/intel/linux-npu-driver/releases> and pick the latest release. Intel publishes `.deb` files built for Ubuntu 24.04 and sometimes newer. Check the release notes for 26.04 / your kernel version first.
2. Download only `intel-driver-compiler-npu_*.deb` and `intel-level-zero-npu_*.deb`. **Skip** `intel-fw-npu` (firmware) unless the release notes say your firmware is too old: Ubuntu's `linux-firmware` already supplies working NPU firmware, as the loaded kernel driver shows. **Skip** the bundled `level-zero` loader too, because Ubuntu's `libze1` is already installed.
3. `sudo apt install ./intel-driver-compiler-npu_*.deb ./intel-level-zero-npu_*.deb`
4. `sudo usermod -aG render $USER`, then log out and back in. Device access currently works only through a seat ACL.
5. Verify: `OPENVINO_TELEMETRY_OPTOUT=1 .venv/bin/python -c "import openvino as ov; print(ov.Core().available_devices)"`. This should now list `NPU`.
6. Roll back: `sudo apt remove intel-driver-compiler-npu intel-level-zero-npu`.

Optional: `sudo apt install libze-intel-gpu1` (in the archive, 26.05) adds Level Zero for the GPU. OpenVINO GPU already works without it through OpenCL.
