"""Quick start: python -m flow to record and transcribe."""

import sys
import time

from flow.controller import FlowController, State


def main():
    """Interactive recording session."""
    print("\n" + "=" * 60)
    print("🎤 Pinky Flow - Quick Dictation")
    print("=" * 60)

    # Setup callbacks
    transcript = [None]

    def on_state(old, new):
        states = {
            State.IDLE: "⏸️  Idle",
            State.RECORDING: "🔴 Recording...",
            State.PROCESSING: "⏳ Processing...",
            State.INSERTING: "✅ Ready to insert",
        }
        print(f"\n{states.get(new, new.value)}")

    def on_error(msg):
        print(f"\n❌ Error: {msg}")

    def on_transcript(text):
        transcript[0] = text
        print(f"\n📝 Transcribed:")
        print(f"   {text}")
        print(f"\n📋 Text copied to clipboard!")

    # Create controller
    controller = FlowController(
        on_state_changed=on_state,
        on_error=on_error,
        on_transcript=on_transcript,
    )

    print("\n1️⃣  Starting microphone...\n")
    if not controller.start():
        print("❌ Failed to start. Check microphone.")
        sys.exit(1)

    print("🎙️  Speak now! Press Enter when done (or wait 1s of silence).\n")

    try:
        input()
    except KeyboardInterrupt:
        print("\n")

    print("\n2️⃣  Stopping and transcribing...\n")
    if not controller.stop():
        print("❌ Transcription failed.")
        sys.exit(1)

    # Wait for transcript
    for _ in range(30):  # 3 second timeout
        if transcript[0]:
            break
        time.sleep(0.1)

    print("\n" + "=" * 60)
    print("✨ Done! Paste with Ctrl+V")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
