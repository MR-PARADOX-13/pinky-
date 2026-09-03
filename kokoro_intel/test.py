from pathlib import Path
import subprocess

from .engine import KokoroIntel


def main():
    project = Path(__file__).resolve().parent.parent

    model_dir = (
        project
        / "models"
        / "kokoro-82m-int8-ov"
    )

    print()
    print("=" * 60)
    print("      PINKY KOKORO INTEL GPU TEST")
    print("=" * 60)

    text = (
        "Hello, I am Pinky. "
        "Your Intel GPU powered voice assistant."
    )

    engine = KokoroIntel(
        model_dir=model_dir,
        voice="af_heart",
        device="GPU",
    )

    output = project / "kokoro_intel_test_v2.wav"

    engine.synthesize(
        text,
        output,
        speed=1.0,
    )

    print()
    print("🔊 Playing...")
    subprocess.run(
        ["aplay", str(output)],
        check=False,
    )

    print()
    print("=" * 60)
    print("✓ KOKORO INTEL PIPELINE WORKING")
    print("=" * 60)


if __name__ == "__main__":
    main()
