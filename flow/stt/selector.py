"""
Backend selection + fallback (Step 4): picks the highest-priority available
backend, tries to load it, and on any failure logs it and falls to the
next one. faster_whisper_cpu is always last and must always succeed.

Never silent: every attempt (success or failure) is reported through
on_log, so which backend + device actually ran is always visible.
"""

from flow.stt.backends import BACKENDS


def recommend_model_size(profile):
    """A starting point from RAM/accelerator presence - always overridable
    in config.py (WHISPER_MODEL)."""

    # Only CUDA counts: the default engine (faster-whisper) can't use an Intel
    # GPU, and the OpenVINO GPU path fails on Arc 140V. Measured on that laptop
    # (docs/BENCHMARKS.md, 2026-12-03): small.en on CPU takes ~20 s for a 30 s
    # dictation vs ~8 s for base.en, so recommending it there was a bad default.
    has_accelerator = profile.cuda_device_count > 0

    if profile.ram_total_gb < 4:
        return "tiny.en"
    if profile.ram_total_gb >= 16 and has_accelerator:
        return "small.en"
    return "base.en"


class NoBackendAvailableError(RuntimeError):
    pass


class STTSelector:

    def __init__(self, profile, on_log=None):
        self.profile = profile
        self.on_log = on_log or (lambda msg: None)
        self.backend = None  # the currently loaded, working backend

    def candidates(self):
        """Available backends, highest priority first. Each entry is
        (backend_instance, reason) for logging even the ones skipped."""

        scored = []
        for backend_cls in BACKENDS:
            backend = backend_cls()
            available, reason = backend.is_available(self.profile)
            self.on_log(
                f"{backend.name}: {'available' if available else 'unavailable'} ({reason})"
            )
            if available:
                scored.append((backend.priority(self.profile), backend))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [backend for _, backend in scored]

    def select_and_load(self, model_size, config=None):
        """Try each available backend in priority order; return the first
        that loads and passes its smoke test. Raises NoBackendAvailableError
        only if even faster_whisper_cpu fails, which should never happen."""

        config = dict(config or {})
        errors = []

        for backend in self.candidates():
            try:
                backend.load(model_size, config)
            except Exception as error:
                errors.append(f"{backend.name}: {error}")
                self.on_log(f"{backend.name} failed to load: {error}")
                continue

            self.on_log(f"Selected {backend.name}, device_used={backend.device_used}")
            self.backend = backend
            return backend

        raise NoBackendAvailableError(
            "No STT backend could be loaded, including the CPU fallback. "
            f"Attempts: {'; '.join(errors)}"
        )
