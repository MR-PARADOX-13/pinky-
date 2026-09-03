from faster_whisper import (
    WhisperModel,
)

from config import (
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
)


class SpeechToText:

    def __init__(self):

        print(
            "📝 Loading Faster-Whisper..."
        )

        self.model = WhisperModel(
            WHISPER_MODEL,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
        )

        print(
            "✅ Whisper loaded."
        )

    def transcribe(self, audio):

        if audio is None:
            return ""

        segments, info = (
            self.model.transcribe(
                audio,
                beam_size=5,
                vad_filter=True,
                condition_on_previous_text=False,
            )
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
            if segment.text.strip()
        )

        return text.strip()
