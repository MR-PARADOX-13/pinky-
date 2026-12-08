# Pinky Flow

Private, offline voice dictation for Linux. Press a shortcut, speak, press it again. Your words go to the clipboard, or straight into the app you are typing in.

Built for GNOME on Ubuntu first. Other desktops are not tested yet.

## Privacy promise

- Speech recognition runs on your computer (Whisper models via faster-whisper). No account, no API key, no cloud.
- Audio stays in memory and is never saved to disk.
- Dictated text is not written to logs. Logs only record how many characters were produced.
- No telemetry. OpenVINO's own telemetry is switched off.
- The network is used only when you choose to download a speech model. After that, dictation never uses the network.

Details: [docs/PRIVACY.md](docs/PRIVACY.md).

## Formatting

Choose Raw, Light (default) or Smart in Preferences → Formatting; the preview shows the result before you dictate. Smart mode applies spoken corrections, removes exact false starts and formats spoken lists, and a meaning guard rolls back any step that would change numbers, negations, names or links. `pinky-flow paste-original` copies the unformatted transcript of your last dictation. Settings: [docs/CONFIGURATION.md](docs/CONFIGURATION.md); design: [docs/INTELLIGENCE_ENGINE.md](docs/INTELLIGENCE_ENGINE.md).

## Status: release candidate (1.0.0, unreleased)

On the reference machine (ThinkPad E14 Gen 7, Ubuntu 26.04, GNOME 50 on Wayland), clipboard output, the window and the recording indicator are marked as passing in [docs/release/PHASE14_COMPATIBILITY_MATRIX.md](docs/release/PHASE14_COMPATIBILITY_MATRIX.md). Recording passes unit tests; its manual check is still pending. The automated test suite passes.

Not yet verified:

- The snap package (not built or tested yet, not published).
- Automatic typing ("insert" mode) across real apps. See [docs/TEXT_INSERTION_COMPATIBILITY.md](docs/TEXT_INSERTION_COMPATIBILITY.md).
- GNOME on X11, KDE and XFCE.
- The new first-run setup window.
- Benchmarks for most models.

Full list: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Install

### Snap (not published yet)

After publication:

    sudo snap install pinky-ai

The snap has not been built or tested yet. See [docs/INSTALL.md](docs/INSTALL.md) for installing a local build.

### From source

    sudo apt install libportaudio2 libdbus-1-dev pkg-config libcairo2-dev libgirepository-2.0-dev \
                     gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-atspi-2.0 wl-clipboard libnotify-bin
    python3 -m venv .venv
    .venv/bin/pip install -e ".[dbus]"
    scripts/flow/install-systemd-service.sh
    scripts/flow/install-desktop-file.sh
    scripts/flow/install-shell-extension.sh

Full steps, including uninstall: [docs/INSTALL.md](docs/INSTALL.md).

## Quick start

    pinky-flow models download base.en   # one-time, ~145 MB
    pinky-flow models use base.en
    pinky-flow setup-hotkey              # binds Super+Alt+D

Press Super+Alt+D, speak, press it again. Paste with Ctrl+V.

Five-minute guide: [docs/QUICKSTART.md](docs/QUICKSTART.md).

## Hardware requirements

- A 64-bit CPU. Transcription runs on the CPU by default; no GPU is needed.
- A microphone.
- Disk space for one model: 75 MB (tiny.en) to 1.6 GB (large-v3-turbo).
- RAM: measured peak about 490 MB with base.en. On 8 GB or less, use base or small models.

Measured on the reference machine (Intel Core Ultra 7 258V, CPU, int8): base.en with English pinned transcribes at about 0.11x real time (0.78 s mean per ~8 s clip). Other models are not benchmarked yet. Sources: [docs/BENCHMARKS.md](docs/BENCHMARKS.md), [docs/HARDWARE_COMPATIBILITY.md](docs/HARDWARE_COMPATIBILITY.md).

GPU notes: NVIDIA (CUDA) support exists but is untested. The OpenVINO GPU path does not work on Intel Arc 140V. AMD GPUs fall back to CPU.

## Screenshots

TODO (owner): capture these from the real app and save them in `docs/screenshots/`:

- `window.png`: the main Pinky Flow window
- `preferences.png`: the Preferences dialog
- `first-run.png`: the first-run setup window
- `indicator.png`: the GNOME recording indicator while recording

## Documentation

- [Install](docs/INSTALL.md)
- [Quick start](docs/QUICKSTART.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Privacy](docs/PRIVACY.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Licensing](docs/LICENSING.md)
- [Hardware compatibility](docs/HARDWARE_COMPATIBILITY.md) and [benchmarks](docs/BENCHMARKS.md)
- [Architecture](docs/PINKY_FLOW_ARCHITECTURE.md)
- [Adding an STT backend](docs/ADDING_A_BACKEND.md)
- [Contributing](CONTRIBUTING.md) and [changelog](CHANGELOG.md)
- [Testing guide](TESTING.md)

## License

TODO (owner): this repository has no LICENSE file yet. See [docs/LICENSING.md](docs/LICENSING.md).

---

## Pinky assistant (separate from Flow)

This repo also contains Pinky, a hybrid local/online voice assistant (`main.py`, `core/`, `tools/`). It is not part of the Pinky Flow release and is not shipped in the snap. Unlike Flow, the assistant can use the network (web search, OpenRouter).

Features: Faster-Whisper STT, Piper/Kokoro TTS, Ollama (local) and OpenRouter (online) with automatic routing, SQLite memory, a request planner, and tools for web search, page extraction, local files, PDFs, calculator, system info, a Linux command layer, clipboard, screenshots, camera, tasks, notes, timers, date/time and RSS.

### Setup

Create the virtualenv from a normal terminal, **not** from inside the VS Code snap. A snapped editor puts its own Python path into the venv, and that path disappears when the snap updates.

    uv venv --python 3.13 .venv
    uv pip install --python .venv/bin/python -e ".[assistant,dev]"

Kokoro TTS also needs `espeak-ng` and the model in `models/kokoro-82m-int8-ov` (see `scripts/setup/setup_kokoro_intel.sh`).

### Run

    ./scripts/runtime/start_pinky.sh

or, with the venv active: `pinky`.

### Microphone

`.venv/bin/python -m flow.audio.devices` lists input devices. To use one that isn't the system default, set `PINKY_INPUT_DEVICE` in `.env` to part of its name (e.g. `Mic1`). This keeps working after replugging, unlike an index. Recording stops itself after 120 s, or if the mic stops sending audio.

### Tests

    .venv/bin/python -m pytest

Hardware and network scripts (mic, GPU, Ollama, OpenRouter) live in `tests/manual/` and are run by hand from the repo root, e.g. `PYTHONPATH=. .venv/bin/python tests/manual/test_voice.py`.

### Security and API keys

Pinky does NOT have unrestricted shell execution by default (`ALLOW_SHELL=false`). Dangerous commands require confirmation.

Online AI: set `OPENROUTER_API_KEY=...` in `.env`. Do not commit `.env`.

Offline AI: Ollama with `gemma4:latest`.

Directories used: `data/documents`, `data/downloads`, `data/screenshots`, `memory/`, `logs/`, `skills/`.
