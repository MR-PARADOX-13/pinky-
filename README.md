# 💗 Pinky V3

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
    uv pip install --python .venv/bin/python -e ".[dev]"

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
