"""
Pinky TextToSpeech interface.

Kokoro Intel GPU is now the primary TTS engine.

Piper is intentionally NOT removed from the environment.
The previous implementation is backed up by the integration
script and can be restored if required.
"""

from .kokoro_tts import KokoroTTS


class TextToSpeech:
    """
    Drop-in Pinky TTS interface.

    Existing code can continue doing:

        tts = TextToSpeech()
        tts.speak(answer)

    without knowing which TTS engine is underneath.
    """

    def __init__(self):
        self.engine = KokoroTTS()

    def speak(self, text):
        return self.engine.speak(text)

    def speak_streaming(self, text):
        return self.engine.speak_streaming(text)

    def synthesize(self, text, speed=None):
        return self.engine.synthesize(
            text,
            speed=speed,
        )

    def warmup(self):
        return self.engine.warmup()
