"""Selector/fallback tests using fake backends - no real models loaded."""

from unittest.mock import patch

import pytest

from flow.hardware.profile import HardwareProfile
from flow.stt.backend import STTBackend, Capabilities
from flow.stt.selector import STTSelector, NoBackendAvailableError, recommend_model_size


class FakeBackend(STTBackend):
    """Configurable fake: choose availability, priority, and whether load() raises."""

    def __init__(self, name, available=True, priority=0, fails=False, device="CPU"):
        self.name = name
        self._available = available
        self._priority = priority
        self._fails = fails
        self._device = device
        self.loaded = False

    def is_available(self, profile):
        return self._available, "fake reason"

    def priority(self, profile):
        return self._priority

    def load(self, model_size, config):
        if self._fails:
            raise RuntimeError(f"{self.name} deliberately fails")
        self.loaded = True

    def transcribe(self, audio, hotwords=None):
        return "fake transcript"

    def unload(self):
        self.loaded = False

    @property
    def device_used(self):
        return self._device if self.loaded else None


def _profile():
    return HardwareProfile()


def test_picks_highest_priority_available_backend():
    low = FakeBackend("low", available=True, priority=1)
    high = FakeBackend("high", available=True, priority=100)

    with patch("flow.stt.selector.BACKENDS", [lambda: low, lambda: high]):
        selector = STTSelector(_profile())
        backend = selector.select_and_load("base.en")

    assert backend.name == "high"
    assert high.loaded is True
    assert low.loaded is False  # never even tried


def test_falls_back_when_highest_priority_fails_to_load():
    log = []
    failing = FakeBackend("failing", available=True, priority=100, fails=True)
    working = FakeBackend("working", available=True, priority=10)

    with patch("flow.stt.selector.BACKENDS", [lambda: failing, lambda: working]):
        selector = STTSelector(_profile(), on_log=log.append)
        backend = selector.select_and_load("base.en")

    assert backend.name == "working"
    assert any("failing failed to load" in line for line in log)  # never silent


def test_unavailable_backend_is_never_attempted():
    unavailable = FakeBackend("unavailable", available=False, priority=100)
    working = FakeBackend("working", available=True, priority=1)

    with patch("flow.stt.selector.BACKENDS", [lambda: unavailable, lambda: working]):
        selector = STTSelector(_profile())
        backend = selector.select_and_load("base.en")

    assert backend.name == "working"
    assert unavailable.loaded is False


def test_raises_when_every_backend_fails():
    a = FakeBackend("a", available=True, priority=10, fails=True)
    b = FakeBackend("b", available=True, priority=1, fails=True)

    with patch("flow.stt.selector.BACKENDS", [lambda: a, lambda: b]):
        selector = STTSelector(_profile())
        with pytest.raises(NoBackendAvailableError):
            selector.select_and_load("base.en")


def test_device_used_reflects_the_backend_that_actually_ran():
    gpu_backend = FakeBackend("gpu", available=True, priority=100, device="GPU")

    with patch("flow.stt.selector.BACKENDS", [lambda: gpu_backend]):
        selector = STTSelector(_profile())
        backend = selector.select_and_load("base.en")

    assert backend.device_used == "GPU"


def test_log_reports_every_candidate_not_just_the_winner():
    log = []
    a = FakeBackend("a", available=True, priority=1)
    b = FakeBackend("b", available=False, priority=100)

    with patch("flow.stt.selector.BACKENDS", [lambda: a, lambda: b]):
        STTSelector(_profile(), on_log=log.append).select_and_load("base.en")

    joined = "\n".join(log)
    assert "a: available" in joined
    assert "b: unavailable" in joined


def test_recommend_model_size_tiny_for_low_ram():
    profile = HardwareProfile(ram_total_gb=2)
    assert recommend_model_size(profile) == "tiny.en"


def test_recommend_model_size_small_with_ram_and_cuda():
    profile = HardwareProfile(ram_total_gb=30, cuda_device_count=1)
    assert recommend_model_size(profile) == "small.en"


def test_recommend_model_size_ignores_intel_gpu_the_default_engine_cannot_use():
    profile = HardwareProfile(ram_total_gb=30, openvino_devices=["CPU", "GPU"])
    assert recommend_model_size(profile) == "base.en"


def test_recommend_model_size_base_default():
    profile = HardwareProfile(ram_total_gb=8, openvino_devices=["CPU"])
    assert recommend_model_size(profile) == "base.en"
