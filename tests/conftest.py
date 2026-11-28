import wave
from pathlib import Path

import numpy as np
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def speech_en():
    """5.4 s of English speech (Kokoro TTS, 16 kHz mono): voiced from ~0.33 s to ~4.80 s.

    Text: "Pinky is listening, so please speak clearly. The final words must never be cut off."
    """
    with wave.open(str(FIXTURES / "speech_en.wav")) as wav:
        assert wav.getframerate() == 16000 and wav.getnchannels() == 1
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16)
    return pcm.astype(np.float32) / 32768
