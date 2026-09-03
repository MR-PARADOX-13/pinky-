#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$HOME/hybrid-voice-agent"
cd "$PROJECT_DIR"

echo "============================================================"
echo "       PINKY — KOKORO INTEL GPU INTEGRATION"
echo "============================================================"
echo

# ------------------------------------------------------------
# 0. Safety checks
# ------------------------------------------------------------

if [[ ! -d "$PROJECT_DIR" ]]; then
    echo "❌ Project directory not found: $PROJECT_DIR"
    exit 1
fi

if [[ ! -f "$PROJECT_DIR/kokoro_intel/engine.py" ]]; then
    echo "❌ Existing Kokoro Intel engine not found."
    echo "Expected:"
    echo "  $PROJECT_DIR/kokoro_intel/engine.py"
    exit 1
fi

if [[ ! -f "$PROJECT_DIR/models/kokoro-82m-int8-ov/openvino_model.xml" ]]; then
    echo "❌ Kokoro OpenVINO model not found."
    echo "Expected:"
    echo "  models/kokoro-82m-int8-ov/openvino_model.xml"
    exit 1
fi

if [[ ! -d "$PROJECT_DIR/.kokoro-intel-venv" ]]; then
    echo "❌ Kokoro Intel virtual environment not found."
    exit 1
fi

echo "✓ Project found"
echo "✓ Kokoro Intel engine found"
echo "✓ Kokoro OpenVINO model found"
echo "✓ Kokoro Intel environment found"
echo

# ------------------------------------------------------------
# 1. Verify the environment without installing anything
# ------------------------------------------------------------

source "$PROJECT_DIR/.kokoro-intel-venv/bin/activate"

echo "🔎 Checking existing OpenVINO installation..."

python - <<'PY'
import openvino as ov

core = ov.Core()

print("OpenVINO:", ov.get_version())
print("Devices:")

for device in core.available_devices:
    print("  ✓", device)

if "GPU" not in core.available_devices:
    raise SystemExit("❌ Intel GPU is not available through OpenVINO.")

print("✓ Intel GPU available")
PY

echo

# ------------------------------------------------------------
# 2. Verify no NVIDIA/CUDA stack gets introduced
# ------------------------------------------------------------

echo "🔎 Checking for CUDA/PyTorch packages..."

if python - <<'PY'
import importlib.util

bad = []

for module in ["torch", "torchvision", "torchaudio"]:
    if importlib.util.find_spec(module):
        bad.append(module)

if bad:
    print("WARNING:", ", ".join(bad), "already installed")
else:
    print("✓ No PyTorch packages installed")
PY
then
    true
fi

echo

# ------------------------------------------------------------
# 3. Backup existing TTS files
# ------------------------------------------------------------

BACKUP_DIR="$PROJECT_DIR/backups/kokoro_integration_$(date +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"

echo "💾 Creating backup..."

for file in \
    "voice/tts.py" \
    "voice/kokoro_tts.py"
do
    if [[ -f "$PROJECT_DIR/$file" ]]; then
        cp -a "$PROJECT_DIR/$file" "$BACKUP_DIR/"
        echo "   ✓ Backed up $file"
    fi
done

echo "✓ Backup: $BACKUP_DIR"
echo

# ------------------------------------------------------------
# 4. Create production Kokoro TTS wrapper
# ------------------------------------------------------------

echo "📁 Creating production Kokoro TTS wrapper..."

mkdir -p "$PROJECT_DIR/voice"

cat > "$PROJECT_DIR/voice/kokoro_tts.py" <<'PY'
import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

from kokoro_intel.engine import KokoroIntel


PROJECT_DIR = Path(__file__).resolve().parent.parent

KOKORO_MODEL_DIR = PROJECT_DIR / "models" / "kokoro-82m-int8-ov"

KOKORO_DEVICE = os.getenv("PINKY_KOKORO_DEVICE", "GPU")

KOKORO_VOICE = os.getenv(
    "PINKY_KOKORO_VOICE",
    "af_heart",
)

KOKORO_SPEED = float(
    os.getenv(
        "PINKY_KOKORO_SPEED",
        "1.0",
    )
)


class KokoroTTS:
    """
    Production TTS interface for Pinky.

    Uses the already-installed:
        Kokoro INT8
        OpenVINO
        Intel Arc GPU

    The model is loaded once and reused for the entire process.
    """

    def __init__(
        self,
        model_dir=KOKORO_MODEL_DIR,
        voice=KOKORO_VOICE,
        device=KOKORO_DEVICE,
        speed=KOKORO_SPEED,
    ):
        self.model_dir = Path(model_dir)
        self.voice_name = voice
        self.device = device
        self.speed = speed

        self._lock = threading.Lock()

        print("🔊 Loading Kokoro Intel TTS...")
        print(f"   Device: {self.device}")
        print(f"   Voice:  {self.voice_name}")
        print(f"   Speed:  {self.speed}")
        print(f"   Model:  {self.model_dir}")

        start = time.perf_counter()

        self.engine = KokoroIntel(
            model_dir=self.model_dir,
            voice=self.voice_name,
            device=self.device,
        )

        elapsed = time.perf_counter() - start

        print(f"✓ Kokoro TTS ready in {elapsed:.2f}s")

    @staticmethod
    def clean_for_speech(text):
        if not text:
            return ""

        text = str(text)

        # Remove fenced code blocks.
        text = re.sub(
            r"```.*?```",
            "",
            text,
            flags=re.DOTALL,
        )

        # Markdown links -> visible text.
        text = re.sub(
            r"\[([^\]]+)\]\([^)]+\)",
            r"\1",
            text,
        )

        # URLs.
        text = re.sub(
            r"https?://\S+",
            "",
            text,
        )

        # Markdown headings.
        text = re.sub(
            r"^\s*#{1,6}\s*",
            "",
            text,
            flags=re.MULTILINE,
        )

        # Bullets.
        text = re.sub(
            r"^\s*[-*+]\s+",
            "",
            text,
            flags=re.MULTILINE,
        )

        # Bold / italic.
        text = re.sub(
            r"\*\*(.*?)\*\*",
            r"\1",
            text,
        )

        text = re.sub(
            r"__(.*?)__",
            r"\1",
            text,
        )

        text = re.sub(
            r"\*(.*?)\*",
            r"\1",
            text,
        )

        # Inline code.
        text = re.sub(
            r"`([^`]*)`",
            r"\1",
            text,
        )

        # Remove common UI emojis.
        text = re.sub(
            r"[🤖🔊⚠️✅❌🔥💡📌🚀🎯💗]",
            "",
            text,
        )

        # Remove control characters.
        text = text.replace("\x00", " ")

        # Normalize whitespace.
        text = re.sub(
            r"\s+",
            " ",
            text,
        ).strip()

        return text

    @staticmethod
    def split_sentences(text):
        if not text:
            return []

        text = re.sub(
            r"\s+",
            " ",
            text.strip(),
        )

        # Protect common abbreviations.
        abbreviations = {
            "Mr.": "Mr",
            "Mrs.": "Mrs",
            "Ms.": "Ms",
            "Dr.": "Dr",
            "Prof.": "Prof",
            "Sr.": "Sr",
            "Jr.": "Jr",
            "i.e.": "ie",
            "e.g.": "eg",
        }

        for original, replacement in abbreviations.items():
            text = text.replace(
                original,
                replacement,
            )

        parts = re.split(
            r"(?<=[.!?])\s+",
            text,
        )

        return [
            part.strip()
            for part in parts
            if part.strip()
        ]

    def _play_waveform(self, waveform):
        if waveform is None:
            return

        waveform = np.asarray(
            waveform,
            dtype=np.float32,
        )

        if waveform.size == 0:
            return

        fd, wav_path = tempfile.mkstemp(
            suffix=".wav",
        )

        os.close(fd)

        try:
            self.engine.save_wav(
                waveform,
                wav_path,
            )

            subprocess.run(
                [
                    "aplay",
                    "-q",
                    wav_path,
                ],
                check=False,
            )

        finally:
            try:
                os.remove(wav_path)
            except OSError:
                pass

    def synthesize(
        self,
        text,
        speed=None,
    ):
        text = self.clean_for_speech(text)

        if not text:
            return np.zeros(
                0,
                dtype=np.float32,
            )

        if speed is None:
            speed = self.speed

        # The existing OpenVINO infer request is reused.
        # The lock prevents concurrent inference requests
        # from corrupting the shared request state.
        with self._lock:
            return self.engine.generate(
                text,
                speed=speed,
            )

    def speak(
        self,
        text,
        speed=None,
    ):
        text = self.clean_for_speech(text)

        if not text:
            return

        print()
        print("🔊 PINKY SPEAKING...")

        start = time.perf_counter()

        waveform = self.synthesize(
            text,
            speed=speed,
        )

        generation_time = (
            time.perf_counter() - start
        )

        audio_duration = (
            len(waveform)
            / self.engine.SAMPLE_RATE
            if len(waveform)
            else 0.0
        )

        print(
            f"   Generated: "
            f"{audio_duration:.2f}s audio "
            f"in {generation_time:.3f}s"
        )

        if audio_duration:
            print(
                f"   Effective RTF: "
                f"{generation_time / audio_duration:.3f}"
            )

        self._play_waveform(waveform)

    def speak_streaming(
        self,
        text,
        speed=None,
    ):
        """
        Generate and play one sentence at a time.

        This is the first stage of Pinky's low-latency
        response pipeline.
        """

        text = self.clean_for_speech(text)

        if not text:
            return []

        sentences = self.split_sentences(text)

        if not sentences:
            return []

        results = []

        print()
        print(
            f"🔊 PINKY STREAMING "
            f"({len(sentences)} sentences)"
        )

        for index, sentence in enumerate(
            sentences,
            start=1,
        ):
            print()
            print(
                f"   Sentence "
                f"{index}/{len(sentences)}"
            )
            print(
                f"   {sentence}"
            )

            start = time.perf_counter()

            waveform, stats = self.engine.generate(
                sentence,
                speed=self.speed if speed is None else speed,
                return_stats=True,
            )

            generation_time = (
                time.perf_counter() - start
            )

            print(
                f"   Audio: "
                f"{stats['audio_duration']:.2f}s"
            )

            print(
                f"   Generation: "
                f"{generation_time:.3f}s"
            )

            print(
                f"   RTF: "
                f"{stats['rtf']:.3f}"
            )

            self._play_waveform(waveform)

            results.append(
                {
                    "text": sentence,
                    "waveform": waveform,
                    "stats": stats,
                }
            )

        return results

    def warmup(self):
        """
        Warm up the Intel GPU/OpenVINO execution path.

        This is intentionally a tiny utterance.
        """

        print("🔥 Warming up Kokoro Intel GPU...")

        start = time.perf_counter()

        self.synthesize(
            "Hello.",
            speed=self.speed,
        )

        elapsed = (
            time.perf_counter() - start
        )

        print(
            f"✓ Warm-up completed in "
            f"{elapsed:.3f}s"
        )
PY

echo "✓ Created voice/kokoro_tts.py"

# ------------------------------------------------------------
# 5. Replace Pinky's existing TTS interface
# ------------------------------------------------------------

echo "🔗 Connecting Pinky's TextToSpeech interface..."

cat > "$PROJECT_DIR/voice/tts.py" <<'PY'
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
PY

echo "✓ Updated voice/tts.py"
echo

# ------------------------------------------------------------
# 6. Create integration test
# ------------------------------------------------------------

echo "🧪 Creating Pinky TTS integration test..."

cat > "$PROJECT_DIR/test_pinky_kokoro.py" <<'PY'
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
PY

echo "✓ Created test_pinky_kokoro.py"
echo

# ------------------------------------------------------------
# 7. Create rollback script
# ------------------------------------------------------------

echo "↩️ Creating rollback script..."

cat > "$PROJECT_DIR/rollback_kokoro_pinky.sh" <<'BASH2'
#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$HOME/hybrid-voice-agent"
cd "$PROJECT_DIR"

LATEST_BACKUP="$(
    find "$PROJECT_DIR/backups" \
        -maxdepth 1 \
        -type d \
        -name 'kokoro_integration_*' \
        -printf '%T@ %p\n' 2>/dev/null \
    | sort -nr \
    | head -n 1 \
    | cut -d' ' -f2-
)"

if [[ -z "${LATEST_BACKUP:-}" ]]; then
    echo "❌ No Kokoro integration backup found."
    exit 1
fi

echo "Restoring:"
echo "$LATEST_BACKUP"
echo

if [[ -f "$LATEST_BACKUP/tts.py" ]]; then
    cp -a "$LATEST_BACKUP/tts.py" "$PROJECT_DIR/voice/tts.py"
    echo "✓ Restored voice/tts.py"
fi

if [[ -f "$LATEST_BACKUP/kokoro_tts.py" ]]; then
    cp -a "$LATEST_BACKUP/kokoro_tts.py" "$PROJECT_DIR/voice/kokoro_tts.py"
    echo "✓ Restored voice/kokoro_tts.py"
fi

echo
echo "✓ Rollback complete."
BASH2

chmod +x "$PROJECT_DIR/rollback_kokoro_pinky.sh"

echo "✓ Created rollback_kokoro_pinky.sh"
echo

# ------------------------------------------------------------
# 8. Verify imports
# ------------------------------------------------------------

echo "🔎 Verifying Pinky imports..."

python - <<'PY'
from voice.kokoro_tts import KokoroTTS
from voice.tts import TextToSpeech

print("✓ voice.kokoro_tts import OK")
print("✓ voice.tts import OK")
print("✓ TextToSpeech interface available")
PY

echo

# ------------------------------------------------------------
# 9. Check actual Pinky main imports
# ------------------------------------------------------------

echo "🔎 Checking main.py compatibility..."

if [[ -f "$PROJECT_DIR/main.py" ]]; then
    python - <<'PY'
import main

print("✓ main.py imports successfully")
PY
else
    echo "⚠️ main.py not found — skipping main import test"
fi

echo

# ------------------------------------------------------------
# 10. Run actual integration test
# ------------------------------------------------------------

echo "============================================================"
echo "              RUNNING LIVE TTS TEST"
echo "============================================================"
echo

python "$PROJECT_DIR/test_pinky_kokoro.py"

echo

# ------------------------------------------------------------
# 11. Final status
# ------------------------------------------------------------

echo "============================================================"
echo "          ✓ PINKY KOKORO INTEGRATION COMPLETE"
echo "============================================================"
echo
echo "Primary TTS:"
echo "  Kokoro INT8 + OpenVINO"
echo "  Intel Arc GPU"
echo "  Voice: af_heart"
echo
echo "Existing model:"
echo "  NOT modified"
echo
echo "Existing OpenVINO:"
echo "  NOT modified"
echo
echo "NVIDIA/CUDA:"
echo "  NOT installed"
echo
echo "Piper:"
echo "  Existing files backed up"
echo
echo "Backup:"
echo "  $BACKUP_DIR"
echo
echo "Rollback:"
echo "  ./rollback_kokoro_pinky.sh"
echo
echo "Integration test:"
echo "  python test_pinky_kokoro.py"
echo
echo "============================================================"
