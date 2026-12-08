"""
Plugin interface every STT backend implements. Backends wrap the existing
engine classes (FasterWhisperSTT, OpenVINOWhisperSTT) rather than
reimplementing transcription - this interface is about selection and
fallback, not a new engine.

Adding a backend: subclass STTBackend, implement is_available/priority/
load/transcribe/unload, add one line to flow/stt/backends/__init__.py's
BACKENDS list. No other code needs to change. See docs/ADDING_A_BACKEND.md.
"""

from dataclasses import dataclass

import numpy as np

# 0.5s of quiet noise, used by load() to smoke-test that a backend can
# actually run inference, not just compile/construct. Deliberately not
# pure silence or None - both short-circuit early in FasterWhisperSTT/
# OpenVINOWhisperSTT.transcribe() without exercising real inference.
SMOKE_TEST_AUDIO = (
    np.random.default_rng(0).normal(0, 0.01, 8000).astype(np.float32)
)


@dataclass
class Capabilities:
    supports_vocabulary_prompt: bool  # hotwords/initial_prompt
    supports_beam_search: bool
    supports_language_forcing: bool
    notes: str = ""


class STTBackend:
    name = "base"
    supported_hardware = "none (abstract base)"
    capabilities = Capabilities(False, False, False)

    def is_available(self, profile):
        """(bool, reason: str). Cheap hardware/software presence check -
        not a guarantee load() will succeed; load() must still handle and
        report its own failures so the registry can fall back."""
        raise NotImplementedError

    def priority(self, profile):
        """Higher runs first when multiple backends are available."""
        raise NotImplementedError

    def load(self, model_size, config):
        """Load the model AND smoke-test it (one short transcribe call).
        A backend that compiles but can't actually run inference (seen
        with OpenVINO GenAI on this project's reference GPU) must raise
        here, not silently report success - the registry's fallback
        chain only works if failures surface at load() time."""
        raise NotImplementedError

    def transcribe(self, audio, hotwords=None, language=None):
        """language: ISO code for this call, None = the loaded default.
        English-only models ignore it."""
        raise NotImplementedError

    def fingerprint(self):
        """What a load failure depends on (e.g. a runtime version), so the
        selector can skip a backend that already failed with the same
        software. None = always retry."""
        return None

    def unload(self):
        """Release the engine. Safe to call even if load() was never called."""
        pass

    @property
    def device_used(self):
        """What actually ran the last transcription, for visible-not-silent
        fallback logging. None before the first successful load()."""
        return None
