from pathlib import Path

from kokoro_intel import (
    KokoroIntel,
    KokoroSentenceStreamer,
)


PROJECT = Path.home() / "hybrid-voice-agent"

MODEL = (
    PROJECT
    / "models"
    / "kokoro-82m-int8-ov"
)


print()
print("=" * 68)
print("       PINKY — KOKORO SENTENCE STREAMING TEST")
print("=" * 68)

engine = KokoroIntel(
    model_dir=MODEL,
    voice="af_heart",
    device="GPU",
)

streamer = KokoroSentenceStreamer(
    engine,
    speed=1.0,
    play_audio=True,
)

text = (
    "Hello, I am Pinky. "
    "I am running on your Intel Arc GPU. "
    "I can speak one sentence at a time. "
    "This is the foundation for real time voice responses."
)

streamer.speak(text)

print()
print("=" * 68)
print("✓ STREAMING TEST COMPLETE")
print("=" * 68)
