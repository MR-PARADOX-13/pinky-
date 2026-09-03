#!/usr/bin/env bash
set -e

cd ~/hybrid-voice-agent

echo "=============================================="
echo "   PINKY — FIX KOKORO LONG RESPONSE LIMIT"
echo "=============================================="

cp voice/kokoro_tts.py \
   "voice/kokoro_tts.py.backup_$(date +%Y%m%d_%H%M%S)"

python - <<'PY'
from pathlib import Path

p = Path("voice/kokoro_tts.py")
text = p.read_text()

old = '''    def speak(self, text):
        speed = self.speed

        waveform = self.synthesize(
            text,
            speed=speed,
        )

        return self._play_waveform(
            waveform
        )
'''

new = '''    def speak(self, text):
        """
        Speak text safely even when the LLM response is longer than
        Kokoro's maximum input sequence.

        Long responses are routed through sentence/chunk streaming
        instead of being sent to the OpenVINO graph as one huge input.
        """
        if not text or not text.strip():
            return False

        # Always use the streaming path for safety.
        # Short responses are still fast because the persistent
        # Kokoro engine is already compiled and warmed up.
        return self.speak_streaming(text)
'''

if old not in text:
    raise SystemExit(
        "Expected speak() block was not found. "
        "No changes were made."
    )

p.write_text(text.replace(old, new, 1))

print("✓ Long-response protection patched")
PY

echo ""
echo "Testing import..."

python - <<'PY'
from voice.tts import TextToSpeech
print("✓ TextToSpeech import OK")
PY

echo ""
echo "=============================================="
echo "✓ PATCH COMPLETE"
echo "=============================================="
echo ""
echo "Kokoro will now split long Pinky responses"
echo "before sending them to the Intel GPU model."
echo ""
echo "Backup created automatically."
