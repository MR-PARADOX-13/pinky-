import time
from pathlib import Path

from kokoro_intel import KokoroIntel


PROJECT = Path.home() / "hybrid-voice-agent"

MODEL = (
    PROJECT
    / "models"
    / "kokoro-82m-int8-ov"
)


print()
print("=" * 68)
print("        PINKY — KOKORO PERSISTENT ENGINE TEST")
print("=" * 68)

engine = KokoroIntel(
    model_dir=MODEL,
    voice="af_heart",
    device="GPU",
)

print()
print("🔥 Testing repeated synthesis...")
print()

tests = [
    "Hello, I am Pinky.",
    "How can I help you today?",
    "The persistent Kokoro engine is now ready.",
]

for i, text in enumerate(
    tests,
    start=1,
):

    start = time.perf_counter()

    waveform, stats = engine.generate(
        text,
        return_stats=True,
    )

    total = time.perf_counter() - start

    print(
        f"Test {i}: "
        f"{stats['audio_duration']:.2f}s audio | "
        f"{stats['inference']:.2f}s inference | "
        f"{total:.2f}s total | "
        f"RTF {stats['rtf']:.3f}"
    )

    output = (
        PROJECT
        / f"kokoro_persistent_{i}.wav"
    )

    engine.save_wav(
        waveform,
        output,
    )

print()
print("=" * 68)
print("✓ PERSISTENT ENGINE TEST COMPLETE")
print("=" * 68)
