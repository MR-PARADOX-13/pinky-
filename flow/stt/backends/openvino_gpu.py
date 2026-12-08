"""OpenVINO GenAI WhisperPipeline on Intel GPU.

OpenVINOWhisperSTT has its own internal GPU->CPU fallback (so it always
returns something if GPU compile fails). That's the right behavior for
direct use, but wrong for backend SELECTION: if GPU silently degrades to
OpenVINO-on-CPU, which is measured slower than faster_whisper_cpu (see
docs/BENCHMARKS.md), the registry would be left running a backend that
quietly picked the worse of two CPU paths. So this backend's load()
checks device_used == "GPU" after the smoke test and raises if the
engine actually fell back - letting the registry correctly move on to a
backend that's actually faster.
"""

from flow.stt.backend import STTBackend, Capabilities, SMOKE_TEST_AUDIO
from flow.stt.openvino_whisper import OpenVINOWhisperSTT


class OpenVINOGPUBackend(STTBackend):
    name = "openvino_gpu"
    supported_hardware = "Intel GPU (Arc iGPU/dGPU) via OpenVINO"
    capabilities = Capabilities(
        supports_vocabulary_prompt=True,
        supports_beam_search=True,
        supports_language_forcing=True,
        notes="GPU path confirmed non-functional on the reference machine's "
              "Arc 140V as of openvino-genai 2026.4.1.0 (compiles, fails at "
              "generate() with 'Not Implemented'). Kept because this may be "
              "fixed upstream or work on other Intel GPUs; load() verifies "
              "GPU is actually used, not just that OpenVINO didn't throw.",
    )

    def __init__(self):
        self._engine = None

    def is_available(self, profile):
        intel_gpu = any(g.vendor == "intel" for g in profile.gpus)
        gpu_in_openvino = "GPU" in profile.openvino_devices
        if intel_gpu and gpu_in_openvino:
            return True, "Intel GPU detected and OpenVINO reports a GPU device"
        return False, "no Intel GPU, or OpenVINO doesn't see one"

    def priority(self, profile):
        return 100  # try first when the hardware claims GPU support

    def load(self, model_size, config):
        model_dir = config.get("openvino_model_dir") or f"models/whisper-{model_size}-int8-ov"
        cache_dir = config.get("openvino_cache_dir", "models/.ov_cache")

        self._engine = OpenVINOWhisperSTT(
            model_dir,
            device="GPU",
            language=config.get("language", "en"),
            beam_size=config.get("beam_size", 5),
            cache_dir=cache_dir,
            hotwords=config.get("hotwords"),
        )
        self._engine.transcribe(SMOKE_TEST_AUDIO)

        if self._engine.device_used != "GPU":
            reason = f"requested GPU but ended up on {self._engine.device_used}"
            self._engine = None
            raise RuntimeError(reason)

    def transcribe(self, audio, hotwords=None, language=None):
        return self._engine.transcribe(audio, language=language, hotwords=hotwords)

    def fingerprint(self):
        try:
            import openvino_genai
            return f"openvino_genai {openvino_genai.__version__}"
        except Exception:
            return None

    def unload(self):
        self._engine = None

    @property
    def device_used(self):
        return self._engine.device_used if self._engine else None
