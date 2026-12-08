"""
Backend selection + fallback (Step 4): picks the highest-priority available
backend, tries to load it, and on any failure logs it and falls to the
next one. faster_whisper_cpu is always last and must always succeed.

Never silent: every attempt (success or failure) is reported through
on_log, so which backend + device actually ran is always visible.
"""

import json
import os
from pathlib import Path

from flow.stt.backends import BACKENDS


def default_failures_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "pinky" / "stt-backend-failures.json"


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

    def __init__(self, profile, on_log=None, failures_path=None):
        self.profile = profile
        self.on_log = on_log or (lambda msg: None)
        self.backend = None  # the currently loaded, working backend
        # With a path, a backend that failed to load (and has a fingerprint,
        # e.g. its runtime version) is skipped on later starts until the
        # fingerprint changes. Measured: the broken OpenVINO GPU attempt cost
        # 9.7 s of every service start on the reference Arc 140V.
        self.failures_path = Path(failures_path) if failures_path else None

    def _failures(self) -> dict:
        try:
            data = json.loads(self.failures_path.read_text())
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, AttributeError):
            return {}

    def _remember_failure(self, backend) -> None:
        fingerprint = backend.fingerprint()
        if self.failures_path is None or fingerprint is None:
            return
        failures = self._failures()
        failures[backend.name] = fingerprint
        try:
            self.failures_path.parent.mkdir(parents=True, exist_ok=True)
            self.failures_path.write_text(json.dumps(failures))
        except OSError:
            pass  # only an optimisation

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

        known_failures = self._failures() if self.failures_path else {}
        for backend in self.candidates():
            fingerprint = backend.fingerprint()
            if fingerprint is not None and known_failures.get(backend.name) == fingerprint:
                self.on_log(f"{backend.name}: skipped, it failed before with {fingerprint} "
                            f"(delete {self.failures_path} to retry)")
                continue
            try:
                backend.load(model_size, config)
            except Exception as error:
                errors.append(f"{backend.name}: {error}")
                self.on_log(f"{backend.name} failed to load: {error}")
                self._remember_failure(backend)
                continue

            self.on_log(f"Selected {backend.name}, device_used={backend.device_used}")
            self.backend = backend
            return backend

        raise NoBackendAvailableError(
            "No STT backend could be loaded, including the CPU fallback. "
            f"Attempts: {'; '.join(errors)}"
        )
