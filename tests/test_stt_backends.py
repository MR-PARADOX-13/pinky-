"""Tests for the backend adapters' own logic (availability/priority/the
openvino_gpu fallback-rejection check) - the underlying engines
(FasterWhisperSTT, OpenVINOWhisperSTT) are tested in test_stt.py and
test_openvino_stt.py, so those are mocked out here.
"""

from unittest.mock import MagicMock, patch

import pytest

from flow.hardware.profile import HardwareProfile, GPUInfo
from flow.stt.backends.faster_whisper_cpu import FasterWhisperCPUBackend
from flow.stt.backends.faster_whisper_cuda import FasterWhisperCUDABackend
from flow.stt.backends.openvino_cpu import OpenVINOCPUBackend
from flow.stt.backends.openvino_gpu import OpenVINOGPUBackend


def test_faster_whisper_cpu_always_available():
    backend = FasterWhisperCPUBackend()
    available, _ = backend.is_available(HardwareProfile())
    assert available is True


def test_faster_whisper_cuda_unavailable_without_cuda_device():
    backend = FasterWhisperCUDABackend()
    available, reason = backend.is_available(HardwareProfile(cuda_device_count=0))
    assert available is False
    assert "no CUDA device" in reason


def test_faster_whisper_cuda_available_with_cuda_device():
    backend = FasterWhisperCUDABackend()
    available, _ = backend.is_available(HardwareProfile(cuda_device_count=1))
    assert available is True


def test_openvino_cpu_unavailable_when_openvino_not_importable():
    backend = OpenVINOCPUBackend()
    available, _ = backend.is_available(HardwareProfile(openvino_devices=[]))
    assert available is False


def test_openvino_gpu_requires_both_intel_gpu_and_openvino_gpu_device():
    backend = OpenVINOGPUBackend()

    no_gpu_hw = HardwareProfile(gpus=[], openvino_devices=["CPU", "GPU"])
    available, _ = backend.is_available(no_gpu_hw)
    assert available is False  # OpenVINO claims GPU but no Intel GPU detected -> suspicious, reject

    amd_gpu = HardwareProfile(gpus=[GPUInfo(vendor="amd", name="Radeon")], openvino_devices=["CPU", "GPU"])
    available, _ = backend.is_available(amd_gpu)
    assert available is False  # OpenVINO GPU plugin is Intel-only in practice

    intel_gpu = HardwareProfile(gpus=[GPUInfo(vendor="intel", name="Arc")], openvino_devices=["CPU", "GPU"])
    available, _ = backend.is_available(intel_gpu)
    assert available is True


def test_openvino_gpu_priority_above_cpu_backends():
    profile = HardwareProfile()
    assert OpenVINOGPUBackend().priority(profile) > FasterWhisperCPUBackend().priority(profile)
    assert OpenVINOGPUBackend().priority(profile) > OpenVINOCPUBackend().priority(profile)


def test_faster_whisper_cpu_priority_above_openvino_cpu():
    """Measured faster on the reference machine - see docs/BENCHMARKS.md."""
    profile = HardwareProfile()
    assert FasterWhisperCPUBackend().priority(profile) > OpenVINOCPUBackend().priority(profile)


def test_openvino_gpu_load_raises_when_engine_falls_back_to_cpu():
    """The critical check: OpenVINOWhisperSTT silently falls back GPU->CPU
    internally, but the backend ADAPTER must treat that as a load failure
    so the registry moves on to a genuinely faster backend instead of
    quietly running the slower OpenVINO-CPU path under a 'GPU' label."""
    backend = OpenVINOGPUBackend()

    with patch("flow.stt.backends.openvino_gpu.OpenVINOWhisperSTT") as mock_cls:
        mock_engine = MagicMock()
        mock_engine.device_used = "CPU"  # requested GPU, silently fell back
        mock_cls.return_value = mock_engine

        with pytest.raises(RuntimeError, match="ended up on CPU"):
            backend.load("base.en", {})

    assert backend.device_used is None  # engine discarded, not left half-set-up


def test_openvino_gpu_load_succeeds_when_engine_actually_uses_gpu():
    backend = OpenVINOGPUBackend()

    with patch("flow.stt.backends.openvino_gpu.OpenVINOWhisperSTT") as mock_cls:
        mock_engine = MagicMock()
        mock_engine.device_used = "GPU"
        mock_cls.return_value = mock_engine

        backend.load("base.en", {})

    assert backend.device_used == "GPU"
