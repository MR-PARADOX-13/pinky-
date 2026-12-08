"""faster-whisper on CPU: the universal, always-available baseline."""

from flow.stt.backend import STTBackend, Capabilities, SMOKE_TEST_AUDIO
from flow.stt.faster_whisper import FasterWhisperSTT


class FasterWhisperCPUBackend(STTBackend):
    name = "faster_whisper_cpu"
    supported_hardware = "any x86-64/ARM64 CPU (CTranslate2)"
    capabilities = Capabilities(
        supports_vocabulary_prompt=True,
        supports_beam_search=True,
        supports_language_forcing=True,
        notes="Measured fastest of all backends on the reference machine "
              "(see docs/BENCHMARKS.md). Final fallback - must always work.",
    )

    def __init__(self):
        self._engine = None

    def is_available(self, profile):
        return True, "always available"

    def priority(self, profile):
        return 10  # lowest of the working backends: universal fallback, not "best"

    def load(self, model_size, config):
        self._engine = FasterWhisperSTT(
            model=model_size,
            device="cpu",
            compute_type=config.get("compute_type", "int8"),
            language=config.get("language", "en"),
            beam_size=config.get("beam_size", 5),
            hotwords=config.get("hotwords"),
            local_files_only=config.get("local_files_only", False),
        )
        self._engine.transcribe(SMOKE_TEST_AUDIO)  # raises if genuinely broken

    def transcribe(self, audio, hotwords=None, language=None):
        return self._engine.transcribe(audio, language=language, hotwords=hotwords)

    def unload(self):
        self._engine = None

    @property
    def device_used(self):
        return "CPU" if self._engine else None
