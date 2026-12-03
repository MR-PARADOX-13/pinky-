# Contributing to Pinky Flow

Thanks for helping. Keep changes small and focused.

## Principles

- **No network in dictation.** The dictation pipeline never connects to the internet. The only network use is a model download the user asks for. The background service never downloads anything.
- **No API keys, no accounts, no telemetry.** Do not add a cloud service or an LLM to the Flow pipeline.
- **Never log dictated text.** Log lengths or counts, not content.
- **Never execute anything from speech.** Voice commands are a fixed allowlist of harmless actions (`flow/commands.py`).
- **Detect hardware, don't install drivers.**
- **CPU must always work.** `faster_whisper_cpu` is the fallback every machine relies on.

## Setup

    python3 -m venv .venv
    .venv/bin/pip install -e ".[dbus,dev]"

System packages are listed in [docs/INSTALL.md](docs/INSTALL.md).

## Tests

    .venv/bin/python -m pytest

Tests must pass without a microphone, GPU, model download or network. Scripts that need hardware live in `tests/manual/` and are run by hand. See [TESTING.md](TESTING.md).

## Adding a speech engine

See [docs/ADDING_A_BACKEND.md](docs/ADDING_A_BACKEND.md). If you have hardware we have not tested (NVIDIA, AMD, Intel NPU), a hardware report helps a lot: run `pinky-flow diagnose --json` and open a "Hardware compatibility report" issue.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/), as in the existing history:

    feat(hotkeys): setup-hotkey with conflict detection
    fix(privacy): opt out of OpenVINO's GA4 telemetry before openvino is imported
    docs: add snap scaffold and phase 14/15 release matrices
    chore: ignore build and snapcraft output

Say why in the body when it is not obvious.

## Claims in docs

Do not write that something works or is fast unless you measured it. Put numbers in [docs/BENCHMARKS.md](docs/BENCHMARKS.md) with the machine, model and commit. Mark the rest as untested.

## Licence

TODO (owner): the repository has no LICENSE yet, so the terms for contributions are not defined. See [docs/LICENSING.md](docs/LICENSING.md).
