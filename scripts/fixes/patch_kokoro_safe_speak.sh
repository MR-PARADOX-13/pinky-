#!/usr/bin/env bash
set -e

cd ~/hybrid-voice-agent

echo "============================================================"
echo "   PATCHING KOKORO LONG-RESPONSE HANDLING"
echo "============================================================"

cp voice/kokoro_tts.py \
   "voice/kokoro_tts.py.backup_$(date +%Y%m%d_%H%M%S)"

python - <<'PY'
from pathlib import Path
import re

p = Path("voice/kokoro_tts.py")
text = p.read_text()

start = text.find("    def speak(\n")

if start == -1:
    raise SystemExit("ERROR: Could not find speak()")

# Find next class method after speak()
next_method = re.search(
    r"\n    def [A-Za-z_][A-Za-z0-9_]*\(",
    text[start + 10:]
)

if next_method:
    end = start + 10 + next_method.start() + 1
else:
    end = len(text)

new_speak = '''    def _safe_chunks(self, text, max_chars=220):
        """
        Split long responses conservatively before Kokoro G2P.

        Kokoro's OpenVINO graph has a roughly 512-token/phoneme
        sequence limit. Character-based chunking is intentionally
        conservative because phonemization can expand text.
        """

        if not text or not text.strip():
            return []

        text = re.sub(r"\\\\s+", " ", text).strip()

        # Split normal sentences first.
        sentences = re.split(
            r"(?<=[.!?])\\\\s+",
            text,
        )

        chunks = []

        for sentence in sentences:

            sentence = sentence.strip()

            if not sentence:
                continue

            if len(sentence) <= max_chars:
                chunks.append(sentence)
                continue

            # Sentence is too long: split by words.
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

                    # Handle an unusually long single word.
                    if len(word) > max_chars:

                        for i in range(
                            0,
                            len(word),
                            max_chars,
                        ):
                            chunks.append(
                                word[i:i + max_chars]
                            )

                        current = ""

                    else:
                        current = word

            if current:
                chunks.append(current)

        return chunks

    def speak(
        self,
        text,
        speed=None,
    ):
        """
        Speak text safely.

        Long LLM responses are automatically split into
        Kokoro-safe chunks. The persistent OpenVINO engine
        is reused for every chunk.
        """

        text = self.clean_for_speech(text)

        if not text:
            return False

        if speed is None:
            speed = self.speed

        print()
        print("🔊 PINKY SPEAKING...")

        chunks = self._safe_chunks(
            text,
            max_chars=220,
        )

        if not chunks:
            return False

        print(
            f"   Kokoro chunks: {len(chunks)}"
        )

        overall_start = time.perf_counter()

        for index, chunk in enumerate(chunks, 1):

            print(
                f"   🎙️ Chunk "
                f"{index}/{len(chunks)}"
            )

            start = time.perf_counter()

            try:

                waveform = self.synthesize(
                    chunk,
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
                    f"      Generated "
                    f"{audio_duration:.2f}s "
                    f"in {generation_time:.3f}s"
                )

                if audio_duration:
                    self._play_waveform(
                        waveform
                    )

            except Exception as error:

                print(
                    f"⚠️ Kokoro chunk "
                    f"{index} failed: {error}"
                )

                raise

        total_time = (
            time.perf_counter() - overall_start
        )

        print(
            f"   ✓ Finished "
            f"{len(chunks)} chunk(s) "
            f"in {total_time:.3f}s"
        )

        return True
'''

p.write_text(
    text[:start] +
    new_speak +
    text[end:]
)

print("✓ speak() replaced successfully")
print("✓ Added _safe_chunks()")
print("✓ Maximum chunk size: 220 characters")
print("✓ Original file backed up")
PY

echo ""
echo "Checking resulting code..."

grep -n "def _safe_chunks" voice/kokoro_tts.py
grep -n "def speak" voice/kokoro_tts.py

echo ""
echo "Checking syntax..."

python -m py_compile voice/kokoro_tts.py

echo "✓ Python syntax OK"

echo ""
echo "============================================================"
echo "✓ PATCH COMPLETE"
echo "============================================================"
