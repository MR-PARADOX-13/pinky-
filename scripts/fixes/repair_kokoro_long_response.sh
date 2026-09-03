#!/usr/bin/env bash
set -e

cd ~/hybrid-voice-agent

echo "============================================================"
echo "   PINKY — KOKORO LONG RESPONSE REPAIR"
echo "============================================================"

cp voice/kokoro_tts.py \
   "voice/kokoro_tts.py.backup_$(date +%Y%m%d_%H%M%S)"

python - <<'PY'
from pathlib import Path
import re

p = Path("voice/kokoro_tts.py")
text = p.read_text()

start = text.find("    def speak(self, text):")

if start == -1:
    raise SystemExit("ERROR: speak() method not found. No changes made.")

# Find the next method at the same indentation level.
match = re.search(
    r"\n    def \w+\(",
    text[start + len("    def speak(self, text):"):]
)

if match:
    end = start + len("    def speak(self, text):") + match.start() + 1
else:
    end = len(text)

new_method = '''    def _kokoro_safe_chunks(self, text, max_chars=260):
        """
        Split text into chunks small enough for Kokoro's
        OpenVINO sequence limit.

        The INT8 Kokoro graph accepts roughly 512 phoneme/token
        positions. Character count is used conservatively here
        because phoneme expansion varies by text.
        """
        if not text or not text.strip():
            return []

        text = re.sub(r"\\\\s+", " ", text).strip()

        # First split at normal sentence boundaries.
        sentences = re.split(
            r"(?<=[.!?])\\\\s+",
            text,
        )

        chunks = []

        for sentence in sentences:
            sentence = sentence.strip()

            if not sentence:
                continue

            # Normal sentence fits comfortably.
            if len(sentence) <= max_chars:
                chunks.append(sentence)
                continue

            # Very long sentence: split by words.
            words = sentence.split()
            current = ""

            for word in words:

                candidate = (
                    word
                    if not current
                    else current + " " + word
                )

                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        chunks.append(current)

                    # Extremely long individual token.
                    if len(word) > max_chars:
                        for i in range(0, len(word), max_chars):
                            chunks.append(
                                word[i:i + max_chars]
                            )
                        current = ""
                    else:
                        current = word

            if current:
                chunks.append(current)

        return chunks

    def speak(self, text):
        """
        Safe Pinky speech entry point.

        Long responses are automatically divided into Kokoro-safe
        chunks so the OpenVINO graph never receives an oversized
        phoneme sequence.
        """
        if not text or not text.strip():
            return False

        print("\\n🔊 PINKY SPEAKING...")

        chunks = self._kokoro_safe_chunks(
            text,
            max_chars=260,
        )

        if not chunks:
            return False

        print(
            f"   Kokoro chunks: {len(chunks)}"
        )

        success = True

        for index, chunk in enumerate(chunks, 1):

            try:
                waveform = self.synthesize(
                    chunk,
                    speed=self.speed,
                )

                self._play_waveform(
                    waveform
                )

                if len(chunks) > 1:
                    print(
                        f"   ✓ Spoken chunk "
                        f"{index}/{len(chunks)}"
                    )

            except Exception as error:

                print(
                    f"⚠️ Kokoro chunk "
                    f"{index} failed: {error}"
                )

                success = False
                break

        return success
'''

p.write_text(
    text[:start] +
    new_method +
    text[end:]
)

print("✓ Replaced KokoroTTS.speak()")
print("✓ Added conservative long-response chunking")
print("✓ Maximum chunk size: 260 characters")
print("✓ Original file backed up")
PY

echo ""
echo "Checking patched methods..."

grep -n -A15 "def _kokoro_safe_chunks" voice/kokoro_tts.py
echo ""
grep -n -A15 "def speak(self, text)" voice/kokoro_tts.py

echo ""
echo "Testing import..."

python - <<'PY'
from voice.tts import TextToSpeech
print("✓ TextToSpeech import OK")
PY

echo ""
echo "============================================================"
echo "✓ LONG RESPONSE PROTECTION INSTALLED"
echo "============================================================"
