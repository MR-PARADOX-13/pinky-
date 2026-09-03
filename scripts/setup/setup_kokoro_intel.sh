#!/usr/bin/env bash
set -euo pipefail

PROJECT="$HOME/hybrid-voice-agent"
VENV="$PROJECT/.kokoro-intel-venv"
PKG="$PROJECT/kokoro_intel"

echo "=============================================="
echo "   PINKY — KOKORO INTEL TTS SETUP"
echo "=============================================="

cd "$PROJECT"

if [[ ! -d "$VENV" ]]; then
    echo "❌ Missing .kokoro-intel-venv"
    echo "Create/install the Intel OpenVINO environment first."
    exit 1
fi

source "$VENV/bin/activate"

echo
echo "🔎 Checking OpenVINO..."

python - <<'PY'
import openvino as ov

print("OpenVINO:", ov.__version__)
print("Devices:")

for device in ov.Core().available_devices:
    print(" ", device)
PY

echo
echo "📁 Creating Kokoro Intel package..."

mkdir -p "$PKG"
mkdir -p "$PROJECT/models"

# ------------------------------------------------
# __init__.py
# ------------------------------------------------

cat > "$PKG/__init__.py" <<'PY'
from .engine import KokoroIntel

__all__ = ["KokoroIntel"]
PY

# ------------------------------------------------
# phonemizer.py
# ------------------------------------------------

cat > "$PKG/phonemizer.py" <<'PY'
import re
import subprocess


class KokoroPhonemizer:
    """
    Lightweight Kokoro-compatible phoneme frontend.

    Uses the system eSpeak NG executable and performs
    conservative cleanup of the resulting phoneme stream.
    """

    def __init__(self, executable="espeak-ng"):
        self.executable = executable

    def phonemize(self, text: str) -> str:
        if not text or not text.strip():
            return ""

        text = str(text).strip()

        result = subprocess.run(
            [
                self.executable,
                "-q",
                "--ipa=3",
                "-v",
                "en-us",
                text,
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        phonemes = result.stdout

        # Preserve boundaries between eSpeak lines.
        phonemes = phonemes.replace("\r\n", " ")
        phonemes = phonemes.replace("\n", " ")

        # Remove zero-width joiner emitted by eSpeak.
        phonemes = phonemes.replace("\u200d", "")

        # Normalize whitespace.
        phonemes = re.sub(r"\s+", " ", phonemes)

        return phonemes.strip()
PY

# ------------------------------------------------
# tokenizer.py
# ------------------------------------------------

cat > "$PKG/tokenizer.py" <<'PY'
import json
from pathlib import Path


class KokoroTokenizer:
    """
    Converts Kokoro phonemes into the token IDs expected
    by the OpenVINO Kokoro model.
    """

    def __init__(self, model_dir):
        self.model_dir = Path(model_dir)

        config_path = self.model_dir / "config.json"

        if not config_path.exists():
            raise FileNotFoundError(
                f"Kokoro config not found: {config_path}"
            )

        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        vocab = self.config.get("vocab")

        if not vocab:
            raise RuntimeError(
                "Kokoro config does not contain a vocabulary."
            )

        self.vocab = vocab

    def encode(self, phonemes: str):
        if not phonemes:
            return []

        unknown = set()

        token_ids = []

        for char in phonemes:
            if char in self.vocab:
                token_ids.append(int(self.vocab[char]))
            else:
                unknown.add(char)

        if unknown:
            printable = ", ".join(
                repr(x) for x in sorted(unknown)
            )

            raise ValueError(
                "Unknown Kokoro phoneme symbols: "
                + printable
            )

        # Kokoro model uses boundary token 0.
        return [0, *token_ids, 0]

    def encode_text(self, phonemizer, text: str):
        phonemes = phonemizer.phonemize(text)
        tokens = self.encode(phonemes)

        return phonemes, tokens
PY

# ------------------------------------------------
# engine.py
# ------------------------------------------------

cat > "$PKG/engine.py" <<'PY'
import time
from pathlib import Path

import numpy as np
import openvino as ov
import soundfile as sf

from .phonemizer import KokoroPhonemizer
from .tokenizer import KokoroTokenizer


class KokoroIntel:
    """
    Kokoro INT8 OpenVINO inference engine for Intel GPUs.

    This implementation intentionally avoids PyTorch/Kokoro Python
    runtime dependencies and executes the exported OpenVINO graph
    directly.
    """

    SAMPLE_RATE = 24000

    def __init__(
        self,
        model_dir="models/kokoro-82m-int8-ov",
        voice="af_heart",
        device="GPU",
    ):
        self.model_dir = Path(model_dir)
        self.voice_name = voice
        self.device = device

        if not self.model_dir.exists():
            raise FileNotFoundError(
                f"Kokoro model directory not found: {self.model_dir}"
            )

        model_path = self.model_dir / "openvino_model.xml"

        if not model_path.exists():
            raise FileNotFoundError(
                f"Kokoro OpenVINO model not found: {model_path}"
            )

        voice_path = self.model_dir / "voices" / f"{voice}.bin"

        if not voice_path.exists():
            raise FileNotFoundError(
                f"Kokoro voice not found: {voice_path}"
            )

        print("🔊 Initializing Kokoro Intel engine...")

        self.core = ov.Core()

        print("   Available devices:")
        for device_name in self.core.available_devices:
            print("    ", device_name)

        print(f"   Device: {device}")

        print("   Compiling Kokoro...")
        start = time.perf_counter()

        self.model = self.core.compile_model(
            str(model_path),
            device,
        )

        elapsed = time.perf_counter() - start

        print(f"   ✓ Compiled in {elapsed:.2f}s")

        self.request = self.model.create_infer_request()

        # ----------------------------------------
        # Load voice pack
        # ----------------------------------------

        voice = np.fromfile(
            voice_path,
            dtype=np.float32,
        )

        if voice.size % 256 != 0:
            raise RuntimeError(
                f"Invalid voice size: {voice.size}"
            )

        self.voice_matrix = voice.reshape(-1, 256)

        print(
            f"   ✓ Voice loaded: "
            f"{voice.size} values "
            f"({self.voice_matrix.shape[0]}, 256)"
        )

        self.phonemizer = KokoroPhonemizer()

        self.tokenizer = KokoroTokenizer(
            self.model_dir
        )

        self.input_ids_port = self.model.input(
            "input_ids"
        )

        self.ref_s_port = self.model.input(
            "ref_s"
        )

        self.speed_port = self.model.input(
            "speed"
        )

        self.output_port = self.model.output(
            "waveform"
        )

        print("   ✓ Kokoro Intel engine ready")

    def _select_voice(self, token_count):
        """
        Kokoro voice files contain 256-dimensional style vectors.

        Select the style vector according to the phoneme/token
        position, matching the structure of the voice pack.
        """

        index = min(
            max(token_count - 2, 0),
            self.voice_matrix.shape[0] - 1,
        )

        return self.voice_matrix[index]

    def generate(self, text: str, speed=1.0):
        if not text or not text.strip():
            return np.array([], dtype=np.float32)

        phonemes, tokens = self.tokenizer.encode_text(
            self.phonemizer,
            text,
        )

        input_ids = np.asarray(
            tokens,
            dtype=np.int64,
        ).reshape(1, -1)

        selected_voice = self._select_voice(
            input_ids.shape[1]
        )

        ref_s = np.asarray(
            selected_voice,
            dtype=np.float32,
        ).reshape(1, 256)

        speed_tensor = np.asarray(
            [speed],
            dtype=np.float32,
        )

        outputs = self.request.infer(
            {
                self.input_ids_port: input_ids,
                self.ref_s_port: ref_s,
                self.speed_port: speed_tensor,
            }
        )

        waveform = outputs[self.output_port]

        waveform = np.asarray(
            waveform,
            dtype=np.float32,
        ).reshape(-1)

        return waveform

    def synthesize(
        self,
        text: str,
        output_path="kokoro_output.wav",
        speed=1.0,
    ):
        start = time.perf_counter()

        waveform = self.generate(
            text,
            speed=speed,
        )

        elapsed = time.perf_counter() - start

        if waveform.size == 0:
            raise RuntimeError(
                "Kokoro generated empty audio."
            )

        sf.write(
            output_path,
            waveform,
            self.SAMPLE_RATE,
        )

        duration = waveform.size / self.SAMPLE_RATE

        print()
        print("🎵 Kokoro synthesis complete")
        print(f"   Audio:     {duration:.2f}s")
        print(f"   Inference: {elapsed:.3f}s")
        print(f"   RTF:       {elapsed / duration:.3f}")
        print(f"   Saved:     {output_path}")

        return waveform

    def speak(
        self,
        text: str,
        speed=1.0,
    ):
        output_path = "/tmp/pinky_kokoro.wav"

        self.synthesize(
            text,
            output_path,
            speed=speed,
        )

        import subprocess

        subprocess.run(
            [
                "aplay",
                "-q",
                output_path,
            ],
            check=False,
        )
PY

# ------------------------------------------------
# test.py
# ------------------------------------------------

cat > "$PKG/test.py" <<'PY'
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
PY

# ------------------------------------------------
# Run import test
# ------------------------------------------------

echo
echo "🧪 Testing package imports..."

python - <<'PY'
from kokoro_intel import KokoroIntel
from kokoro_intel.phonemizer import KokoroPhonemizer
from kokoro_intel.tokenizer import KokoroTokenizer

print("✓ KokoroIntel import OK")
print("✓ Phonemizer import OK")
print("✓ Tokenizer import OK")
PY

echo
echo "=============================================="
echo "✓ KOKORO INTEL PACKAGE CREATED"
echo "=============================================="

echo
echo "Files:"
find "$PKG" -maxdepth 1 -type f -printf "  %f\n" | sort

echo
echo "Run the test with:"
echo
echo "  source .kokoro-intel-venv/bin/activate"
echo "  python -m kokoro_intel.test"
echo
