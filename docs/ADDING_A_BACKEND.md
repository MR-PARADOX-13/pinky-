# Adding an STT backend

Pinky Flow picks an STT backend at runtime based on what hardware is actually
present (`flow/hardware/scanner.py`), tries it, and falls back to the next
one on any failure (`flow/stt/selector.py`). `faster_whisper_cpu` is the
guaranteed-always-works baseline; everything else is an optional, auto-
detected upgrade. This doc is how to add one.

## Before you write any code

Read `flow/stt/backend.py` (the interface) and one existing backend, e.g.
`flow/stt/backends/openvino_cpu.py` — it's ~45 lines and shows the whole
pattern: wrap an existing engine class, don't reimplement transcription.

If your backend targets hardware this project has nothing for yet (AMD GPU
is the open case as of this writing — see `docs/HARDWARE_COMPATIBILITY.md`
§2), check whether a lightweight engine with Python bindings actually exists
for it first. Pulling in a multi-GB framework (PyTorch, a full CUDA stack)
for one backend contradicts this project's "offline-first, lightweight"
goal — if that's genuinely the only option, say so plainly in your PR and
let a maintainer weigh the tradeoff rather than silently adding it.

## The interface

```python
from flow.stt.backend import STTBackend, Capabilities, SMOKE_TEST_AUDIO

class YourBackend(STTBackend):
    name = "your_backend"
    supported_hardware = "one line describing what this needs"
    capabilities = Capabilities(
        supports_vocabulary_prompt=...,  # hotwords/initial_prompt-equivalent?
        supports_beam_search=...,
        supports_language_forcing=...,
        notes="anything a maintainer should know before trusting this",
    )

    def is_available(self, profile: HardwareProfile) -> tuple[bool, str]:
        """Cheap presence check: is the hardware/library there at all?
        This is NOT a guarantee load() will succeed - it's a pre-filter so
        we don't even attempt backends with no chance of working."""

    def priority(self, profile: HardwareProfile) -> int:
        """Higher tries first. Only matters relative to other available
        backends - base it on a REAL measurement in docs/BENCHMARKS.md,
        not a guess. If you haven't benchmarked it, say so and propose a
        conservative (low) priority."""

    def load(self, model_size: str, config: dict) -> None:
        """Construct the underlying engine AND smoke-test it with
        SMOKE_TEST_AUDIO (a short noise buffer - not silence/None, which
        short-circuit early without exercising real inference). Raise on
        ANY failure, including a failure that only shows up at inference
        time, not just at construction/compile time. See openvino_gpu.py
        for why this matters: its underlying engine has its own internal
        GPU->CPU fallback, which load() must detect and reject so the
        registry doesn't end up quietly running a worse backend under a
        misleading name."""

    def transcribe(self, audio, hotwords=None):
        """Delegate to the wrapped engine."""

    def unload(self):
        """Release the engine. Default (STTBackend.unload) is a no-op -
        override only if your engine needs explicit cleanup."""

    @property
    def device_used(self):
        """What actually ran the last transcription - never guess here,
        read it from the underlying engine if it tracks this itself."""
```

## Registering it

One line in `flow/stt/backends/__init__.py`'s `BACKENDS` list. Nothing else
changes — not `selector.py`, not `FlowController`, not the CLI.

```python
from flow.stt.backends.your_backend import YourBackend

BACKENDS = [
    ...,
    YourBackend,
]
```

## Testing it

1. **Unit tests, mocked** (see `tests/test_stt_backends.py`): test
   `is_available()`/`priority()` logic and any fallback-detection you wrote
   in `load()`, with the underlying engine mocked out. These must pass on
   any machine, including CI with none of your hardware.
2. **Run `pinky-flow diagnose`** on your actual hardware. It lists every
   backend's availability + reason, runs the real selection, and benchmarks
   the result (load time, inference time, real-time factor, peak RSS) on
   the bundled sample clip. Use `--json` to get a pasteable, personal-data-
   free report.
3. **Run the WER benchmark**: `PYTHONPATH=. .venv/bin/python
   tests/manual/benchmark_stt.py` compares backends on
   `tests/fixtures/speech_en.wav` with a known reference transcript. Extend
   it with your backend before claiming a priority number — see
   `docs/BENCHMARKS.md` for the format and the honesty bar ("don't claim
   improvement without benchmark numbers" applies to new backends too).
4. Run the existing suite: `PYTHONPATH=. .venv/bin/python -m pytest tests/`.
   Don't break `faster_whisper_cpu` or any other backend.

## What to include in a PR

- The backend file + its `BACKENDS` registration line.
- Unit tests (mocked).
- `pinky-flow diagnose --json` output from the hardware you tested on.
- A row in `docs/HARDWARE_COMPATIBILITY.md` §2, honestly labeled TESTED
  (you ran it and have numbers), UNTESTED (it's implemented and
  auto-detected but you couldn't verify it), or COMMUNITY-TESTED (someone
  else confirmed it works).
- If you have WER/latency numbers, add them to `docs/BENCHMARKS.md` with
  the exact commit, model, device and driver versions — the existing
  entries show the format.
- Never claim a status you didn't verify. "UNTESTED" is a completely fine
  thing to ship; an unverified "TESTED" claim is not.
