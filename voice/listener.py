from config import (
    SAMPLE_RATE,
    CHANNELS,
    CHUNK_SIZE,
    INPUT_DEVICE,
    MAX_RECORDING_SECONDS,
    VAD_THRESHOLD,
    VAD_SPEECH_PAD_MS,
)

from flow.audio.capture import (
    AudioCapture,
    MicrophoneError,
)

from flow.audio.vad import (
    trim_silence,
)


class VoiceListener:
    """Terminal push-to-talk for the Pinky agent: ENTER to start, ENTER to stop."""

    def __init__(self):
        self.capture = AudioCapture(
            device=INPUT_DEVICE,
            sample_rate=SAMPLE_RATE,
            channels=CHANNELS,
            blocksize=CHUNK_SIZE,
            max_seconds=MAX_RECORDING_SECONDS,
        )

    @property
    def recording(self):
        return self.capture.recording

    def record(self):

        try:
            self.capture.start()
        except MicrophoneError as error:
            print(f"🎤 {error}")
            return None

        print("")
        print("🎤 PINKY LISTENING...")
        print("Speak now.")
        print("Press ENTER to stop.")

        try:
            input()
        finally:
            audio = self.capture.stop()

        reason = self.capture.stop_reason

        if reason == AudioCapture.MAX_DURATION:
            print(
                f"⚠️ Recording stopped at the "
                f"{MAX_RECORDING_SECONDS}s limit."
            )

        elif reason == AudioCapture.DISCONNECTED:
            print(
                "⚠️ Microphone stopped sending audio "
                "(disconnected?). Using what was recorded."
            )

        if audio is None:
            return None

        # None when nobody spoke, so Whisper never transcribes pure noise.
        return trim_silence(
            audio,
            threshold=VAD_THRESHOLD,
            pad_ms=VAD_SPEECH_PAD_MS,
        )

    def duration(self, audio):
        return self.capture.duration(audio)
