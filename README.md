# 💗 Pinky V3

Hybrid local/online AI voice assistant with offline dictation engine (Pinky Flow).

## Pinky Flow: Offline Voice Dictation

Standalone dictation pipeline for Linux (no internet, no API keys required).

**Status:** Phase 2 complete — 62 tests passing, ready to test on your device.

### Quick Start

```bash
# Test the core pipeline (no hardware needed)
python -m pytest tests/ -v

# Record and transcribe (interactive)
python3 << 'EOF'
from flow.controller import FlowController
c = FlowController(on_transcript=lambda t: print(f"Result: {t}"))
c.start()
import time; time.sleep(5)  # Speak for 5 seconds
c.stop()
EOF

# Full D-Bus service (optional)
python -m flow.service  # Runs service
# In another terminal:
pinky-flow toggle       # Start/stop recording
pinky-flow-ui           # GTK4/Libadwaita window: start/stop, output mode, preferences
```

### Features

- 🎤 Offline speech recognition (Faster-Whisper, quantized)
- 🔇 Automatic silence trimming (Silero VAD)
- 📋 Text to clipboard with one hotkey
- 🔐 Private (no cloud, no API keys)
- 🛠️ Pluggable backends (capture, STT, insertion, hotkeys)
- 🪟 GTK4/Libadwaita window + floating indicator (GNOME Shell extension)
- 🗣️ Command mode: say "pinky command switch to review mode" — deterministic matching, no LLM

### Architecture

```
Hotkey (manual or xdg-desktop-portal)
  ↓
D-Bus Service (io.github.pinky.Flow)
  ↓
FlowController (state machine: idle → recording → processing → inserting)
  ↓
Audio Pipeline (capture → VAD → STT → clipboard)
```

### Configuration

Edit `config.py` for microphone device, STT model, timeout settings.

See [TESTING.md](TESTING.md) for full testing guide and troubleshooting.

---

## Pinky Agent (Original)

Hybrid local/online AI voice assistant.

## Core

- Faster-Whisper STT
- Piper TTS
- Ollama
- OpenRouter
- Automatic online/offline routing
- Conversation memory
- SQLite persistent memory
- Request planner

## Tools

- Web search
- Web page extraction
- Local file search
- PDF reading
- Calculator
- System information
- Linux command layer
- Clipboard
- Screenshot
- Camera/OpenCV
- Tasks
- Notes
- Timers
- Date/time
- RSS/news

## Directories

data/documents
data/downloads
data/screenshots

memory/
logs/

skills/

## Setup

Create the virtualenv from a normal terminal, **not** from inside the VS Code snap. A snapped editor puts its own Python path into the venv, and that path disappears when the snap updates.

    uv venv --python 3.13 .venv
    uv pip install --python .venv/bin/python -e ".[assistant,dev]"

Kokoro TTS also needs `espeak-ng` and the model in `models/kokoro-82m-int8-ov` (see `scripts/setup/setup_kokoro_intel.sh`).

## Run

    ./scripts/runtime/start_pinky.sh

or, with the venv active:

    pinky

## Microphone

    .venv/bin/python -m flow.audio.devices

lists the input devices. To use one that isn't the system default, set `PINKY_INPUT_DEVICE` in `.env` to part of its name (e.g. `Mic1`), which keeps working after replugging, unlike an index. Recording stops itself after 120 s, or if the mic stops sending audio.

## Tests

    .venv/bin/python -m pytest

Hardware and network scripts (mic, GPU, Ollama, OpenRouter) live in `tests/manual/` and are run by hand from the repo root, e.g. `PYTHONPATH=. .venv/bin/python tests/manual/test_voice.py`.

## Security

Pinky does NOT have unrestricted shell execution by default.

ALLOW_SHELL=false

Dangerous commands require confirmation.

## Online AI

Set:

OPENROUTER_API_KEY=...

inside .env

Do not commit .env.

## Offline AI

Ollama:

gemma4:latest
