"""OpenVINO GenAI WhisperPipeline on CPU.

Measured 1.3-1.6x slower than faster_whisper_cpu for matching model
sizes on the reference machine (docs/BENCHMARKS.md), so its priority is
set below faster_whisper_cpu - it's kept available for completeness and
for machines where it might behave differently, not as a preferred path.
"""

from flow.stt.backend import STTBackend, Capabilities, SMOKE_TEST_AUDIO
from flow.stt.openvino_whisper import OpenVINOWhisperSTT


class OpenVINOCPUBackend(STTBackend):
    name = "openvino_cpu"
    supported_hardware = "any CPU OpenVINO supports (x86-64 verified)"
    capabilities = Capabilities(
        supports_vocabulary_prompt=True,
        supports_beam_search=True,
        supports_language_forcing=True,
        notes="Measured slower than faster_whisper_cpu on the reference "
              "machine for matching model sizes. See docs/BENCHMARKS.md.",
    )

    def __init__(self):
        self._engine = None

    def is_available(self, profile):
        if "CPU" in profile.openvino_devices:
            return True, "OpenVINO reports a CPU device"
        return False, "openvino not importable or reports no CPU device"

    def priority(self, profile):
        return 5  # below faster_whisper_cpu: measured slower for the same model

    def load(self, model_size, config):
        model_dir = config.get("openvino_model_dir") or f"models/whisper-{model_size}-int8-ov"
        cache_dir = config.get("openvino_cache_dir", "models/.ov_cache")

        self._engine = OpenVINOWhisperSTT(
            model_dir,
            device="CPU",
            language=config.get("language", "en"),
            beam_size=config.get("beam_size", 5),
            cache_dir=cache_dir,
            hotwords=config.get("hotwords"),
        )
        self._engine.transcribe(SMOKE_TEST_AUDIO)

    def transcribe(self, audio, hotwords=None, language=None):
        return self._engine.transcribe(audio, language=language, hotwords=hotwords)

    def unload(self):
        self._engine = None

    @property
    def device_used(self):
        return self._engine.device_used if self._engine else None
