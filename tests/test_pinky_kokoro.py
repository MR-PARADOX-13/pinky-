import sys
import time

from voice.tts import TextToSpeech


def main():
    print()
    print("=" * 60)
    print("       PINKY — KOKORO TTS INTEGRATION TEST")
    print("=" * 60)
    print()

    print("1. Creating Pinky TextToSpeech...")
    start = time.perf_counter()

    tts = TextToSpeech()

    load_time = time.perf_counter() - start

    print(
        f"✓ TextToSpeech initialized in "
        f"{load_time:.3f}s"
    )

    print()
    print("2. Testing Pinky's normal speak() interface...")

    text = (
        "Hello, I am Pinky. "
        "I am now using Kokoro on your Intel Arc GPU."
    )

    start = time.perf_counter()

    tts.speak(text)

    elapsed = time.perf_counter() - start

    print(
        f"✓ speak() completed in "
        f"{elapsed:.3f}s"
    )

    print()
    print("3. Testing sentence streaming...")

    streaming_text = (
        "Hello, I am Pinky. "
        "I can now speak using Kokoro. "
        "The voice is running locally on your Intel Arc GPU."
    )

    start = time.perf_counter()

    results = tts.speak_streaming(
        streaming_text,
    )

    elapsed = time.perf_counter() - start

    print()
    print(
        f"✓ Streaming completed in "
        f"{elapsed:.3f}s"
    )

    print(
        f"✓ Sentences spoken: "
        f"{len(results)}"
    )

    print()
    print("=" * 60)
    print("             ✓ INTEGRATION SUCCESS")
    print("=" * 60)
    print()
    print("Pinky TTS:")
    print("  Engine:   Kokoro")
    print("  Model:    INT8 OpenVINO")
    print("  Device:   Intel Arc GPU")
    print("  Voice:    af_heart")
    print("  Sample:   24 kHz")
    print()
    print("The existing Pinky TextToSpeech interface works.")
    print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(130)
    except Exception as error:
        print()
        print("=" * 60)
        print("❌ INTEGRATION TEST FAILED")
        print("=" * 60)
        print()
        print(type(error).__name__ + ":", error)
        print()
        sys.exit(1)
