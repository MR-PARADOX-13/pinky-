"""
Offline speech-to-text with OpenVINO GenAI WhisperPipeline, for Intel iGPU/CPU.

Uses pre-converted, pre-quantized Whisper models from the OpenVINO team's
Hugging Face org (e.g. OpenVINO/whisper-small.en-int8-ov, Apache-2.0,
no conversion step needed). No torch/optimum required at runtime.

Device fallback: GPU is tried first if requested; any compile or runtime
error falls back to CPU once and is logged, never silently. CPU always
works (same guarantee as FasterWhisperSTT).
"""

import json
import sys
from pathlib import Path

import numpy as np

try:  # optional extra (pip install ".[openvino-stt]"); Flow must start without it
    import openvino as ov
    import openvino_genai as ov_genai
except ImportError:
    ov = ov_genai = None


class OpenVINOWhisperSTT:

    def __init__(
        self,
        model_path,
        device="GPU",
        language="en",
        task="transcribe",
        beam_size=5,
        cache_dir=None,
        hotwords=None,
    ):
        if ov_genai is None:
            raise ImportError("openvino-genai is not installed (pip install '.[openvino-stt]')")
        self.model_path = Path(model_path)
        self.language = language
        self.task = task
        self.beam_size = beam_size
        self.hotwords = hotwords or None

        # .en models (e.g. whisper-base.en-int8-ov) are not multilingual and
        # reject an explicit `language`, the same situation faster-whisper's
        # `english_only` models are in.
        gen_config = json.loads(
            (self.model_path / "generation_config.json").read_text()
        )
        self.is_multilingual = gen_config.get("is_multilingual", True)

        # device_used records what actually ran, so a GPU->CPU fallback is
        # always visible to the caller/logs, never silent.
        self.requested_device = device
        self.device_used = None
        self.pipeline = self._load(device, cache_dir)

    def _load(self, device, cache_dir):
        kwargs = {}
        if cache_dir:
            # Avoids recompiling the GPU kernel graph on every process start.
            kwargs.update(dict([ov.properties.cache_dir(str(cache_dir))]))

        try:
            pipeline = ov_genai.WhisperPipeline(
                str(self.model_path), device, **kwargs
            )
            self.device_used = device
            return pipeline
        except Exception as error:
            if device == "CPU":
                raise  # CPU is the last resort; no further fallback.
            print(f"OpenVINO {device} unavailable ({error}); falling back to CPU", file=sys.stderr)
            pipeline = ov_genai.WhisperPipeline(str(self.model_path), "CPU", **kwargs)
            self.device_used = "CPU"
            return pipeline

    def _config(self, language, hotwords):
        config = self.pipeline.get_generation_config()
        if self.is_multilingual:
            language = language or self.language
            config.language = None if language == "auto" else language  # None = detect
            config.task = self.task
        config.num_beams = self.beam_size
        hotwords = hotwords if hotwords is not None else self.hotwords
        if hotwords:
            config.hotwords = hotwords
        return config

    def transcribe(self, audio, language=None, hotwords=None):
        """Return the transcript of `audio` ("" for None/empty audio)."""

        if audio is None or len(audio) == 0:
            return ""

        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        config = self._config(language, hotwords)

        try:
            result = self.pipeline.generate(audio, config)
        except Exception as error:
            if self.device_used == "CPU":
                raise
            print(f"OpenVINO {self.device_used} inference failed ({error}); retrying on CPU", file=sys.stderr)
            self.pipeline = self._load("CPU", None)
            result = self.pipeline.generate(audio, self._config(language, hotwords))

        return str(result).strip()
