from config import (
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
    WHISPER_LANGUAGE,
)

from flow.stt.faster_whisper import (
    FasterWhisperSTT,
)


class SpeechToText:

    def __init__(self):

        print(
            f"📝 Loading Faster-Whisper "
            f"({WHISPER_MODEL})..."
        )

        self.engine = FasterWhisperSTT(
            model=WHISPER_MODEL,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
            language=WHISPER_LANGUAGE,
        )

        print(
            "✅ Whisper loaded."
        )

    def transcribe(self, audio):
        return self.engine.transcribe(audio)
