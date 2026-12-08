"""faster-whisper on NVIDIA GPUs via CTranslate2's built-in CUDA support.

UNTESTED: no NVIDIA hardware was available to verify this. CTranslate2
ships CUDA support in the wheel already used for CPU (confirmed by
calling its CUDA APIs and getting a clean "no driver" error, not an
ImportError), so this adds no new dependency - it only exercises a
capability that was already installed. Auto-detect only: never selected
unless the hardware scan finds a usable CUDA device: never required.
"""

from flow.stt.backend import STTBackend, Capabilities, SMOKE_TEST_AUDIO
from flow.stt.faster_whisper import FasterWhisperSTT


class FasterWhisperCUDABackend(STTBackend):
    name = "faster_whisper_cuda"
    supported_hardware = "NVIDIA GPU with CUDA driver (UNTESTED - no hardware to verify)"
    capabilities = Capabilities(
        supports_vocabulary_prompt=True,
        supports_beam_search=True,
        supports_language_forcing=True,
        notes="UNTESTED on real NVIDIA hardware. Falls back to CPU on any "
              "load/inference error, same as every other backend here.",
    )

    def __init__(self):
        self._engine = None

    def is_available(self, profile):
        if profile.cuda_device_count > 0:
            return True, f"{profile.cuda_device_count} CUDA device(s) detected"
        return False, "no CUDA device detected (nvidia-smi/driver/GPU)"

    def priority(self, profile):
        return 90  # try before CPU if a CUDA device is actually present

    def load(self, model_size, config):
        self._engine = FasterWhisperSTT(
            model=model_size,
            device="cuda",
            compute_type=config.get("cuda_compute_type", "float16"),
            language=config.get("language", "en"),
            beam_size=config.get("beam_size", 5),
            hotwords=config.get("hotwords"),
            local_files_only=config.get("local_files_only", False),
        )
        self._engine.transcribe(SMOKE_TEST_AUDIO)  # raises if CUDA path is broken

    def transcribe(self, audio, hotwords=None, language=None):
        return self._engine.transcribe(audio, language=language, hotwords=hotwords)

    def unload(self):
        self._engine = None

    @property
    def device_used(self):
        return "CUDA" if self._engine else None
