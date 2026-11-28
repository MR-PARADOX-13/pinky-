# Pinky — Existing Architecture (as audited)

Audited: 2026-11-27. Repo `MR-PARADOX-13/pinky-`, branch `main`, single commit `558ea04`.
Method: static reading of every Python module plus `py_compile`. Nothing was executed or installed.

## 1. Runtime flow today

```
main.py
  ├─ VoiceListener.record()        voice/listener.py   sounddevice, ENTER to start/stop
  ├─ SpeechToText.transcribe()     voice/stt.py        faster-whisper "base", CPU int8, vad_filter=True
  ├─ PinkyOrchestrator.process()   core/orchestrator.py
  │    ├─ RequestPlanner.plan()    core/planner.py     keyword/regex: needs_web, is_follow_up
  │    ├─ ConversationMemory       core/memory.py      in-RAM, last 20 messages
  │    ├─ WebSearch                tools/web_search.py ddgs
  │    └─ ModelRouter.ask()        core/router.py      OpenRouter if online+key, else Ollama
  │         ├─ OpenRouterModel     models/openrouter.py
  │         └─ OllamaModel         models/ollama.py    `ollama` python client, gemma4:latest
  └─ TextToSpeech.speak()          voice/tts.py → voice/kokoro_tts.py → kokoro_intel/engine.py
                                                       OpenVINO, device GPU (env PINKY_KOKORO_DEVICE)
```

The entry point is a terminal loop: press Enter, speak, press Enter again. There is no daemon, GUI, hotkey or desktop integration.

## 2. Component inventory

| # | Area | Where | State |
|---|------|-------|-------|
| 1 | Microphone capture | `voice/listener.py` `VoiceListener` | Works. `sd.InputStream` 16 kHz mono float32, blocksize 512. Stop is tied to `input()` (blocking stdin), with no device selection, no cancel and no error handling for a missing device. The stream is opened per recording and closed after it (good: the mic isn't held while idle). |
| 2 | Audio processing | `VoiceListener.duration`, `MIN_RECORDING_SECONDS` | Minimal: duration check only. |
| 2b | VAD | faster-whisper `vad_filter=True` (bundled Silero ONNX). `tests/test_vad.py` is a manual script using `silero_vad` + torch. | Used only *inside* transcription, never to detect speech start or end. |
| 2c | Wake word | `tests/test_wakeword.py` (openwakeword "hey_jarvis") | Experiment only, not wired in. |
| 3 | STT | `voice/stt.py` `SpeechToText` | faster-whisper, model and device in `config.py` (`base`, `cpu`, `int8`). No language selection (auto-detect), beam 5, `condition_on_previous_text=False`. Model downloads silently from Hugging Face on first use (cached in `~/.cache/huggingface`). |
| 4 | Voice orchestration | `main.py` + `core/orchestrator.py` | Synchronous, single-turn. The orchestrator is the agent brain. Its `router`/`tools` arguments are injectable (good for reuse). |
| 5 | TTS | `voice/tts.py` façade → `voice/kokoro_tts.py` → `kokoro_intel/*` | Kokoro-82M INT8 on OpenVINO. Model dir is hard-coded to `<repo>/models/kokoro-82m-int8-ov` (gitignored; must be set up by `scripts/setup/setup_kokoro_intel.sh`). Device defaults to `GPU` with no CPU fallback in code. |
| 6 | Skills | `core/skill_manager.py` (register / list / execute dict), `skills/*/__init__.py` | Registry exists but **nothing registers or calls it**. All 9 skill packages are empty. |
| 6b | Tools | `tools/*.py` (16 modules) | Only `web_search` is used by the orchestrator. `linux`, `files`, `camera`, `screenshot`, `web_reader` and `core/database.py` **fail at import** (see §4). `calculator`, `clipboard`, `datetime_tool`, `news`, `notes`, `tasks`, `timers`, `system` exist but aren't wired. |
| 6c | Permissions | `core/permissions.py` `PermissionManager` | Dangerous-word list plus terminal `input()` confirmation. Only used by `tools/linux.py`. |
| 7 | Configuration | `config.py` module constants + `.env` via python-dotenv | No user config file, no settings persistence, no XDG paths. Kokoro settings come from env vars. |
| 8 | Entry points | `main.py`, `scripts/runtime/start_pinky.sh` (expects `.venv` beside it) | README says `./start_pinky.sh` at the repo root, which doesn't match where the script is. |
| 9 | Linux desktop integration | `tools/clipboard.py` (wl-copy/wl-paste → xclip), `tools/screenshot.py` | Clipboard read/write via CLI tools, unused. No `.desktop` file, no D-Bus, portals, notifications or hotkeys. |
| 10 | Dependencies and packaging | `requirements.txt` (unpinned) | Lists `piper-tts` (no longer used for TTS). Missing `openvino`, `soundfile`, `torch`, `silero_vad` and `openwakeword`, which code/tests import. No `pyproject.toml`, no packaging. |

## 3. Reusable seams

- `VoiceListener` — the capture primitive to generalise (callback/queue design is sound).
- `SpeechToText` — already faster-whisper. Becomes the first STT backend.
- faster-whisper's bundled Silero VAD (`faster_whisper.vad`) — offline VAD with **no torch dependency**.
- `OllamaModel` — reusable for Smart Cleanup, but it hard-wires the Pinky personality system prompt, so it needs an optional `system_prompt` parameter.
- `PinkyOrchestrator(router=..., tools=...)` — injectable. Mode 3 can call `process()` unchanged.
- `PermissionManager` — reuse for Mode 3, but its confirmation is terminal `input()` and needs a UI-capable confirm hook.
- `SkillManager` — the right place to register Mode 3 actions.
- `ClipboardTool` — a starting point for the clipboard fallback.
- `KokoroTTS` — untouched by dictation, optional spoken feedback only.

## 4. Defects found (pre-existing)

1. `config.py` doesn't define `ALLOW_SHELL`, `BASE_DIR`, `DATA_DIR`, `DOCUMENTS_DIR`, `MEMORY_DIR`, `SCREENSHOTS_DIR` or `WEB_READER_MAX_CHARS`. Six modules raise `ImportError`, including `core/database.py` (the persistent memory the README advertises).
2. `tools/linux.py:104` checks only the first word against an allowlist, then runs the whole string with `shell=True`, so `ls; rm -rf ~` bypasses it. The allowlist includes `python`, `pip` and `cat`. **This must be fixed before any voice-command mode can reach it.**
3. `ModelRouter.internet_available()` makes a request to google.com before *every* answer. That leaks activity timing and adds latency. Dictation must never call it.
4. `KokoroTTS` defaults to device `GPU` with no fallback, so it crashes on machines without the Intel GPU runtime.
5. Model and data paths are relative to the repo, which won't work inside a read-only snap.
6. Tests are mostly manual hardware scripts (`input()`, real mic, real GPU). Only `tests/test_core.py` / `test_imports.py` are automatable.
7. Clutter: three `voice/kokoro_tts.py.backup_*` files and five one-off `scripts/fixes/*.sh`.

## 5. Local install observation (this machine)

`/home/sunny/hybrid-voice-agent` is the same commit (`558ea04`) with local changes (`voice/tts.py` uses Piper there) plus `memory/pinky.db`, `models_data/piper` and the Kokoro model.
**Both its virtualenvs (`.venv`, `.kokoro-intel-venv`) are broken.** They were created from inside the VS Code snap, and their interpreter path `~/snap/code/259/...` no longer exists (current revisions are 280/281). The installed packages are still on disk (faster-whisper 1.2.1, ctranslate2 4.8.2, OpenVINO 2026.3.1, onnxruntime 1.29, piper 1.7, openwakeword 0.4).
Lesson for the product: never create virtualenvs from a snapped editor's terminal, and never embed interpreter paths that can disappear.
