# Pinky Flow — Phase 0 Audit

Date: 2026-11-27 · Repo commit `558ea04` · Auditor: Claude Code (static analysis, no code executed)

Companion documents:
- [EXISTING_ARCHITECTURE.md](EXISTING_ARCHITECTURE.md) — what exists
- [PINKY_FLOW_ARCHITECTURE.md](PINKY_FLOW_ARCHITECTURE.md) — target design
- [IMPLEMENTATION_ROADMAP.md](IMPLEMENTATION_ROADMAP.md) — phases and exit criteria
- [HARDWARE_COMPATIBILITY.md](HARDWARE_COMPATIBILITY.md) — measured hardware and plan

## 1. Verdict

Pinky has a working *push-Enter-to-talk* voice agent: sounddevice capture, faster-whisper STT, Ollama/OpenRouter, and Kokoro TTS on OpenVINO. **It has no dictation, hotkey, text insertion, GUI, settings persistence or packaging.**
The audio capture and STT layers are a sound base to generalise. Six modules currently fail to import, and one tool has a shell-injection flaw. Both must be fixed before building on top.

## 2. Answers to the ten audit questions

| # | Question | Finding |
|---|----------|---------|
| 1 | Mic / audio input | `voice/listener.py`: sounddevice `InputStream`, 16 kHz mono float32, stop via stdin. No device selection, cancel or disconnect handling. |
| 2 | Audio processing | Duration check only. |
| 3 | STT | `voice/stt.py`: faster-whisper `base`, CPU, int8, beam 5, built-in Silero VAD filter, language auto. |
| 4 | Voice orchestration | `main.py` loop → `PinkyOrchestrator.process()` (planner, memory, web search, router). |
| 5 | Kokoro TTS | `voice/tts.py` → `voice/kokoro_tts.py` → `kokoro_intel/engine.py`: Kokoro-82M INT8 OpenVINO on `GPU`, model in repo-relative gitignored dir, no CPU fallback. |
| 6 | Skills | `core/skill_manager.py` registry exists, unused. All `skills/*` packages empty. Only `web_search` of 16 tools is wired. |
| 7 | Configuration | `config.py` constants + `.env`. 7 referenced constants missing. No XDG paths or user settings. |
| 8 | Entry points | `main.py`. `scripts/runtime/start_pinky.sh` (path doesn't match the README). |
| 9 | Linux desktop integration | Only `tools/clipboard.py` (wl-copy/xclip CLI) and `tools/screenshot.py`, both unwired. |
| 10 | Dependencies / packaging | Unpinned `requirements.txt` that is out of date (missing openvino, soundfile, torch, silero_vad, openwakeword; still lists piper-tts). No packaging. |

## 3. What can be reused

- **Audio capture pattern** (`VoiceListener`): callback → queue, stream opened only while recording.
- **faster-whisper STT** (`SpeechToText`), plus its **bundled Silero VAD ONNX**, which gives VAD without adding torch.
- **`OllamaModel`** for Smart Cleanup (after making the system prompt optional).
- **`PinkyOrchestrator`**, **`SkillManager`** and **`PermissionManager`** for command mode.
- **`ClipboardTool`** logic for the clipboard fallback.
- **Kokoro TTS / `kokoro_intel`** — kept as-is for the agent. Its OpenVINO device handling is a template for STT acceleration.

## 4. What must be built

Controller/state machine, D-Bus service, device-aware capture, streaming VAD endpointing, STT backend abstraction, deterministic formatter, Smart Cleanup diff guard, insertion chain (portal / XTest / clipboard), portal global shortcuts + CLI toggle, GTK4/Libadwaita UI and indicator, model manager, hardware probe, XDG settings, opt-in history, snap packaging, automated test suite.

## 5. What existing components change

| File | Change | Why |
|------|--------|-----|
| `config.py` | Add missing constants. XDG/snap-aware paths. | Fix ImportErrors. Snap is read-only. |
| `voice/listener.py`, `voice/stt.py` | Become thin wrappers over `flow/` | One implementation, agent keeps its API |
| `models/ollama.py` | Optional `system_prompt`, host, `available()` | Reuse for cleanup without the personality prompt |
| `core/permissions.py` | Pluggable confirm callback | GUI confirmation instead of `input()` |
| `tools/linux.py` | argv list, `shell=False`, strict allowlist | Security; reachable from command mode |
| `voice/kokoro_tts.py` | Model dir from settings; GPU→CPU fallback | Snap paths and portability |
| `requirements.txt` | → `pyproject.toml` with optional extras `[agent]`, `[flow]`, `[openvino]` | Lean snap; reproducible installs |

Not changed: orchestrator logic, router, planner, memory, OpenRouter, Kokoro engine internals.

## 6. Recommended STT backend

**Default: faster-whisper (CTranslate2, CPU int8)**:
- Pinky already uses it.
- It's MIT licensed and ships pip wheels with no system dependencies.
- It runs on every x86-64 and arm64 machine.
- It includes Silero VAD.
- It supports Telugu through multilingual Whisper.

**Accelerated option: OpenVINO GenAI Whisper on the Intel GPU.** OpenVINO is already a Pinky dependency for Kokoro, and it's measured as available here. It becomes the default on Intel only if Phase 4/11 benchmarks show a real latency or power win.

**Not default:**
- whisper.cpp: extra native build surface, revisit if benchmarks favour it.
- Vosk: no Telugu, low accuracy.

**Default model size is undecided until benchmarked.** The expected candidates are:
- `base` (~145 MB) as the lightweight default.
- `small` (~480 MB) or `large-v3-turbo` (~1.6 GB int8) recommended for Telugu. Small Whisper models are known to be weak on Telugu, so this needs measuring and must not be assumed.

## 7. Snap confinement — what it permits

| Capability | Strict snap | Mechanism |
|------------|-------------|-----------|
| Microphone | ✅ | `audio-record` (PulseAudio/PipeWire-pulse). **Not auto-connected by default**: needs `snap connect` or a store-granted auto-connect. |
| Playback (TTS, beeps) | ✅ | `audio-playback`, auto-connects |
| GTK4 / Libadwaita window | ✅ | `gnome` extension (`desktop`, `wayland`, `x11`) |
| Global shortcuts | ✅ where the portal exists | xdg-desktop-portal GlobalShortcuts (GNOME 48+, KDE) |
| Text injection (Wayland) | ✅ with one-time user consent | xdg-desktop-portal RemoteDesktop (+ Clipboard). **Must be proven in the Phase 6 spike.** |
| Text injection (X11) | ✅ | `x11` plug, XTest |
| Clipboard | ⚠️ | Portal Clipboard, or GTK clipboard when focused. `wl-copy` inside the snap is unreliable on GNOME. |
| `/dev/uinput` (ydotool) | ❌ not without a privileged interface | Not used. Non-snap only. |
| Intel GPU (OpenVINO) | ✅ expected | `opengl` plug covers `/dev/dri`. Bundle the OpenCL/Level Zero user-space or use a content snap. Verify. |
| Intel NPU `/dev/accel` | ❓ likely blocked | No known standard interface. Document as non-snap if so. |
| Models outside the snap | ✅ | `$SNAP_USER_COMMON` |
| Talk to host Ollama | ✅ | `network` plug, `localhost:11434` |
| Root | not needed | — |

If any feature works only in classic or devmode, it gets documented and served by the clipboard fallback. **Confinement is never weakened silently.**

## 8. Security and privacy findings

- `tools/linux.py` `shell=True` injection: fix in Phase 1.
- `ModelRouter.internet_available()` pings google.com before every agent reply. Keep it out of dictation, and consider replacing it with on-failure fallback.
- No telemetry found in Pinky code. OpenVINO has an optional telemetry package (`openvino_telemetry`) installed in the local venv. Disable it with the `OPENVINO_TELEMETRY_OPTOUT=1` env var and leave the package out of the snap.
- `.env` is gitignored correctly. No secrets found in the repo.

## 9. Licensing notes (verify at Phase 12)

faster-whisper MIT · CTranslate2 MIT · Whisper weights MIT · Silero VAD MIT · OpenVINO Apache-2.0 · Kokoro-82M Apache-2.0 · Vosk Apache-2.0 · Parakeet CC-BY-4.0 · Gemma: Gemma Terms (user-downloaded via Ollama, never bundled).

## 10. Open questions for you

1. **Language priority:** is Telugu accuracy a v1 requirement or a v1.x requirement? It drives the default model size and the first-run download (≈150 MB vs ≈1.6 GB).
2. **GNOME-only v1?** Your machine is GNOME 50 Wayland. Shipping GNOME + X11 first, then KDE, reduces Phase 6/14 risk.
3. **Snap name** `pinky-ai`: not yet checked for availability. Needs a Snap Store account (`snapcraft register`).
4. **NPU:** do you want me to document how *you* would install the Intel NPU user-space driver for benchmarking? Pinky itself will never install it.
