"""Backend registry. To add a backend: write flow/stt/backends/your_backend.py
implementing STTBackend (see flow/stt/backend.py and ADDING_A_BACKEND.md),
then add one line to BACKENDS below. No other code needs to change."""

from flow.stt.backends.openvino_gpu import OpenVINOGPUBackend
from flow.stt.backends.openvino_cpu import OpenVINOCPUBackend
from flow.stt.backends.faster_whisper_cuda import FasterWhisperCUDABackend
from flow.stt.backends.faster_whisper_cpu import FasterWhisperCPUBackend

BACKENDS = [
    OpenVINOGPUBackend,
    FasterWhisperCUDABackend,
    OpenVINOCPUBackend,
    FasterWhisperCPUBackend,  # last: universal fallback, must always work
]
