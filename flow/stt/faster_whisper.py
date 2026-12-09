"""
Offline speech-to-text with faster-whisper (CTranslate2, CPU int8).

The model is loaded once and reused. Audio is 16 kHz mono float32.
"""

import numpy as np
from faster_whisper import WhisperModel


class FasterWhisperSTT:

    def __init__(
        self,
        model="base.en",
        device="cpu",
        compute_type="int8",
        language="en",
        beam_size=5,
        cpu_threads=0,
        local_files_only=False,
        hotwords=None,
    ):
        # language: an ISO code such as "en", or None to auto-detect (multilingual models only).
        # Auto-detection on short clips is a common source of wrong-language garbage, so dictation pins it.
        self.model_name = model
        self.language = language
        self.beam_size = beam_size
        # hotwords: space-separated proper nouns/jargon that bias decoding
        # without needing to be spoken (unlike initial_prompt, which the
        # model treats as preceding context and can echo into the output).
        self.hotwords = hotwords or None

        self.model = WhisperModel(
            model,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
            local_files_only=local_files_only,
        )

    @property
    def english_only(self):
        return not self.model.model.is_multilingual

    def transcribe(self, audio, language=None, hotwords=None):
        """Return the transcript of `audio` ("" for None/empty audio)."""

        if audio is None or len(audio) == 0:
            return ""

        language = language or self.language
        if language == "auto":
            language = None  # Whisper detects it
        hotwords = hotwords if hotwords is not None else self.hotwords

        segments, _info = self.model.transcribe(
            np.asarray(audio, dtype=np.float32).reshape(-1),
            language=None if self.english_only else language,
            beam_size=self.beam_size,
            vad_filter=True,
            condition_on_previous_text=False,
            hotwords=hotwords,
        )

        return " ".join(
            segment.text.strip()
            for segment in segments
            if segment.text.strip()
        ).strip()
