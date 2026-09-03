import sys
from config import (
    APP_NAME,
    VERSION,
    MIN_RECORDING_SECONDS,
)

from core.orchestrator import (
    PinkyOrchestrator,
)

from voice.listener import (
    VoiceListener,
)

from voice.stt import (
    SpeechToText,
)

from voice.tts import (
    TextToSpeech,
)


def banner():

    print("")
    print("=" * 64)
    print(
        f"              💗 {APP_NAME.upper()} "
        f"V{VERSION}"
    )
    print("=" * 64)
    print("")
    print("🎤 Voice")
    print("📝 Speech recognition")
    print("🧠 AI reasoning")
    print("🌐 Online AI")
    print("📴 Offline AI")
    print("🔎 Web search")
    print("🌍 Web reading")
    print("📁 Local files")
    print("📄 PDF")
    print("🧮 Calculator")
    print("🖥️ System tools")
    print("🐧 Linux tools")
    print("📋 Clipboard")
    print("📸 Camera")
    print("🖼️ Screenshot")
    print("💾 Persistent memory")
    print("📝 Notes")
    print("✅ Tasks")
    print("⏰ Timers")
    print("🛡️ Security layer")
    print("")
    print("Press ENTER to speak.")
    print("Press Ctrl+C to exit.")
    print("")


def main():

    banner()

    print(
        "🔧 Loading Pinky components..."
    )

    listener = VoiceListener()

    stt = SpeechToText()

    tts = TextToSpeech()
    tts.warmup()

    assistant = (
        PinkyOrchestrator()
    )

    print("")
    print(
        "=============================================================="
    )
    print("                 ✅ PINKY IS READY")
    print(
        "=============================================================="
    )
    print("")

    try:

        while True:

            input(
                "⏎ Press ENTER to talk..."
            )

            audio = (
                listener.record()
            )

            if audio is None:

                print(
                    "⚠️ No audio detected."
                )

                continue

            duration = (
                listener.duration(
                    audio
                )
            )

            if (
                duration
                < MIN_RECORDING_SECONDS
            ):

                print(
                    "⚠️ Recording too short."
                )

                continue

            print(
                f"🎤 Recorded "
                f"{duration:.1f} seconds."
            )

            print(
                "📝 Transcribing..."
            )

            user_text = (
                stt.transcribe(
                    audio
                )
            )

            if not user_text:

                print(
                    "⚠️ I couldn't "
                    "understand that."
                )

                continue

            print("")
            print(
                f"👤 You: {user_text}"
            )

            print(
                "🧠 Pinky is thinking..."
            )

            answer, backend = (
                assistant.process(
                    user_text
                )
            )

            if not answer:

                print(
                    "⚠️ No response."
                )

                continue

            print("")
            print(
                f"🤖 Pinky [{backend}]:"
            )

            print(answer)

            tts.speak(answer)

    except KeyboardInterrupt:

        print("")
        print("")
        print(
            "👋 Pinky shutting down."
        )
        print(
            "Goodbye!"
        )


if __name__ == "__main__":
    main()
