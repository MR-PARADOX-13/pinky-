#!/usr/bin/env bash
set -euo pipefail

cd ~/hybrid-voice-agent

FILE="kokoro_intel/phonemizer.py"

echo "🔧 Patching Kokoro phoneme sanitizer..."

cp "$FILE" "$FILE.backup.$(date +%Y%m%d_%H%M%S)"

python - <<'PY'
from pathlib import Path

path = Path("kokoro_intel/phonemizer.py")
text = path.read_text()

# Add unicodedata import
if "import unicodedata" not in text:
    text = text.replace(
        "import subprocess\n",
        "import subprocess\nimport unicodedata\n",
        1,
    )

old = '''        # Normalize whitespace.
        phonemes = re.sub(r"\\s+", " ", phonemes)

        return phonemes.strip()
'''

new = '''        # Normalize Unicode.
        #
        # eSpeak NG can emit combining phonetic marks such as
        # U+0329 COMBINING VERTICAL LINE BELOW.
        # Kokoro's vocabulary does not contain these combining
        # characters, so remove them while preserving the base
        # phoneme.
        phonemes = unicodedata.normalize("NFC", phonemes)

        # Explicitly remove Kokoro-incompatible syllabic marker.
        phonemes = phonemes.replace("\\u0329", "")

        # Remove any remaining Unicode combining marks that
        # are not part of Kokoro's phoneme vocabulary.
        phonemes = "".join(
            char
            for char in phonemes
            if not unicodedata.combining(char)
        )

        # Normalize whitespace.
        phonemes = re.sub(r"\\s+", " ", phonemes)

        return phonemes.strip()
'''

if old not in text:
    raise SystemExit(
        "❌ Expected phoneme section was not found. "
        "No changes were applied."
    )

text = text.replace(old, new, 1)

path.write_text(text)

print("✓ Source patched")
PY

python -m py_compile "$FILE"

echo
echo "=============================================="
echo "✓ Kokoro phoneme sanitizer installed"
echo "=============================================="
echo

echo "🧪 Testing phonemizer..."

python - <<'PY'
import unicodedata

from kokoro_intel.phonemizer import KokoroPhonemizer

phonemizer = KokoroPhonemizer()

tests = [
    "Hello, I am Pinky.",
    "This is a research paper about quantum computing.",
    "The quantum algorithm uses optimization techniques.",
    "Quantum computing uses qubits and superposition.",
]

for text in tests:
    print()
    print("TEXT:", text)

    phonemes = phonemizer.phonemize(text)

    combining = [
        f"U+{ord(char):04X}"
        for char in phonemes
        if unicodedata.combining(char)
    ]

    print("PHONEMES:", phonemes)
    print("Remaining combining marks:", combining)

    if combining:
        raise SystemExit(
            f"❌ Combining marks still present: {combining}"
        )

print()
print("✓ All phoneme tests passed")
PY

echo
echo "📦 Latest backup:"
ls -1t "$FILE.backup."* | head -1

echo
echo "=============================================="
echo "✓ PATCH COMPLETE"
echo "=============================================="
