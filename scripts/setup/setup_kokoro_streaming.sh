#!/usr/bin/env bash
set -euo pipefail

cd "$HOME/hybrid-voice-agent"
source .kokoro-intel-venv/bin/activate

echo "============================================================"
echo "      PINKY — KOKORO PERSISTENT + STREAMING ENGINE"
echo "============================================================"

mkdir -p kokoro_intel

# ------------------------------------------------------------
# Persistent engine
# ------------------------------------------------------------

cat > kokoro_intel/engine.py <<'PY'
import time
import wave
from pathlib import Path

import numpy as np
import openvino as ov

from .phonemizer import KokoroPhonemizer
from .tokenizer import KokoroTokenizer


class KokoroIntel:
    SAMPLE_RATE = 24000

    def __init__(
        self,
        model_dir,
        voice="af_heart",
        device="GPU",
    ):
        self.model_dir = Path(model_dir)
        self.voice_name = voice
        self.device = device

        print("🔊 Initializing persistent Kokoro Intel engine...")
        print(f"   Device: {device}")
        print(f"   Voice:  {voice}")

        self.phonemizer = KokoroPhonemizer()
        self.tokenizer = KokoroTokenizer(self.model_dir)

        self.core = ov.Core()

        print("   Compiling OpenVINO model...")
        start = time.perf_counter()

        self.model = self.core.read_model(
            self.model_dir / "openvino_model.xml"
        )

        self.compiled_model = self.core.compile_model(
            self.model,
            device,
        )

        self.infer_request = self.compiled_model.create_infer_request()

        elapsed = time.perf_counter() - start

        print(f"   ✓ Compiled in {elapsed:.2f}s")

        # ----------------------------------------------------
        # Load voice once
        # ----------------------------------------------------

        voice_path = self.model_dir / "voices" / f"{voice}.bin"

        if not voice_path.exists():
            raise FileNotFoundError(
                f"Kokoro voice not found: {voice_path}"
            )

        self.voice = np.fromfile(
            voice_path,
            dtype=np.float32,
        ).reshape(-1, 256)

        print(
            f"   ✓ Voice loaded: "
            f"{self.voice.size} values "
            f"{self.voice.shape}"
        )

        print("   ✓ Persistent Kokoro engine ready")

    # --------------------------------------------------------
    # Select style
    # --------------------------------------------------------

    def _select_voice(self, token_count):
        index = min(
            max(token_count - 2, 0),
            len(self.voice) - 1,
        )

        return self.voice[index]

    # --------------------------------------------------------
    # Prepare inputs
    # --------------------------------------------------------

    def _prepare(self, text, speed):

        phonemes = self.phonemizer.phonemize(text)

        token_ids = self.tokenizer.encode(
            phonemes
        )

        input_ids = np.asarray(
            [0, *token_ids, 0],
            dtype=np.int64,
        )

        input_ids = input_ids.reshape(
            1,
            -1,
        )

        style = self._select_voice(
            input_ids.shape[1]
        )

        ref_s = style.reshape(
            1,
            256,
        ).astype(np.float32)

        speed_array = np.asarray(
            [speed],
            dtype=np.float32,
        )

        return (
            input_ids,
            ref_s,
            speed_array,
        )

    # --------------------------------------------------------
    # Generate waveform
    # --------------------------------------------------------

    def generate(
        self,
        text,
        speed=1.0,
        return_stats=False,
    ):

        if not text or not text.strip():
            return (
                (np.zeros(0, dtype=np.float32), {})
                if return_stats
                else np.zeros(0, dtype=np.float32)
            )

        start_total = time.perf_counter()

        input_ids, ref_s, speed_array = self._prepare(
            text,
            speed,
        )

        start_inference = time.perf_counter()

        result = self.infer_request.infer(
            {
                "input_ids": input_ids,
                "ref_s": ref_s,
                "speed": speed_array,
            }
        )

        inference_time = (
            time.perf_counter()
            - start_inference
        )

        waveform = np.asarray(
            result["waveform"]
        ).squeeze().astype(np.float32)

        total_time = (
            time.perf_counter()
            - start_total
        )

        duration = (
            len(waveform)
            / self.SAMPLE_RATE
        )

        rtf = (
            inference_time / duration
            if duration > 0
            else 0.0
        )

        stats = {
            "tokens": input_ids.shape[1],
            "audio_duration": duration,
            "inference": inference_time,
            "total": total_time,
            "rtf": rtf,
        }

        if return_stats:
            return waveform, stats

        return waveform

    # --------------------------------------------------------
    # Save WAV
    # --------------------------------------------------------

    def save_wav(
        self,
        waveform,
        output_path,
    ):

        waveform = np.asarray(
            waveform,
            dtype=np.float32,
        )

        waveform = np.clip(
            waveform,
            -1.0,
            1.0,
        )

        pcm = (
            waveform * 32767
        ).astype(np.int16)

        with wave.open(
            str(output_path),
            "wb",
        ) as wav:

            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(
                self.SAMPLE_RATE
            )

            wav.writeframes(
                pcm.tobytes()
            )
PY


# ------------------------------------------------------------
# Sentence splitter
# ------------------------------------------------------------

cat > kokoro_intel/streaming.py <<'PY'
import re
import subprocess
import tempfile
import os

import numpy as np


class KokoroSentenceStreamer:

    def __init__(
        self,
        engine,
        speed=1.0,
        play_audio=True,
    ):
        self.engine = engine
        self.speed = speed
        self.play_audio = play_audio

    # --------------------------------------------------------
    # Split response into natural speech chunks
    # --------------------------------------------------------

    @staticmethod
    def split_sentences(text):

        if not text:
            return []

        text = re.sub(
            r"\s+",
            " ",
            text.strip(),
        )

        # Protect common abbreviations
        text = re.sub(
            r"\bMr\.",
            "Mr",
            text,
        )
        text = re.sub(
            r"\bMrs\.",
            "Mrs",
            text,
        )
        text = re.sub(
            r"\bDr\.",
            "Dr",
            text,
        )

        parts = re.split(
            r"(?<=[.!?])\s+",
            text,
        )

        sentences = []

        for part in parts:

            part = part.strip()

            if part:
                sentences.append(part)

        return sentences

    # --------------------------------------------------------
    # Play waveform
    # --------------------------------------------------------

    def _play(self, waveform):

        if not self.play_audio:
            return

        fd, path = tempfile.mkstemp(
            suffix=".wav"
        )

        os.close(fd)

        try:

            self.engine.save_wav(
                waveform,
                path,
            )

            subprocess.run(
                [
                    "aplay",
                    "-q",
                    path,
                ],
                check=False,
            )

        finally:

            try:
                os.remove(path)
            except OSError:
                pass

    # --------------------------------------------------------
    # Stream
    # --------------------------------------------------------

    def speak(self, text):

        sentences = self.split_sentences(
            text
        )

        if not sentences:
            return []

        results = []

        for index, sentence in enumerate(
            sentences,
            start=1,
        ):

            print()
            print(
                f"🔊 Sentence {index}/"
                f"{len(sentences)}"
            )
            print(
                f"   {sentence}"
            )

            waveform, stats = (
                self.engine.generate(
                    sentence,
                    speed=self.speed,
                    return_stats=True,
                )
            )

            results.append(
                {
                    "text": sentence,
                    "waveform": waveform,
                    "stats": stats,
                }
            )

            print(
                f"   Audio: "
                f"{stats['audio_duration']:.2f}s"
            )

            print(
                f"   Inference: "
                f"{stats['inference']:.2f}s"
            )

            print(
                f"   RTF: "
                f"{stats['rtf']:.3f}"
            )

            self._play(
                waveform
            )

        return results
PY


# ------------------------------------------------------------
# Package export
# ------------------------------------------------------------

cat > kokoro_intel/__init__.py <<'PY'
from .engine import KokoroIntel
from .streaming import KokoroSentenceStreamer

__all__ = [
    "KokoroIntel",
    "KokoroSentenceStreamer",
]
PY


# ------------------------------------------------------------
# Persistent engine test
# ------------------------------------------------------------

cat > test_kokoro_persistent.py <<'PY'
import time
from pathlib import Path

from kokoro_intel import KokoroIntel


PROJECT = Path.home() / "hybrid-voice-agent"

MODEL = (
    PROJECT
    / "models"
    / "kokoro-82m-int8-ov"
)


print()
print("=" * 68)
print("        PINKY — KOKORO PERSISTENT ENGINE TEST")
print("=" * 68)

engine = KokoroIntel(
    model_dir=MODEL,
    voice="af_heart",
    device="GPU",
)

print()
print("🔥 Testing repeated synthesis...")
print()

tests = [
    "Hello, I am Pinky.",
    "How can I help you today?",
    "The persistent Kokoro engine is now ready.",
]

for i, text in enumerate(
    tests,
    start=1,
):

    start = time.perf_counter()

    waveform, stats = engine.generate(
        text,
        return_stats=True,
    )

    total = time.perf_counter() - start

    print(
        f"Test {i}: "
        f"{stats['audio_duration']:.2f}s audio | "
        f"{stats['inference']:.2f}s inference | "
        f"{total:.2f}s total | "
        f"RTF {stats['rtf']:.3f}"
    )

    output = (
        PROJECT
        / f"kokoro_persistent_{i}.wav"
    )

    engine.save_wav(
        waveform,
        output,
    )

print()
print("=" * 68)
print("✓ PERSISTENT ENGINE TEST COMPLETE")
print("=" * 68)
PY


# ------------------------------------------------------------
# Streaming test
# ------------------------------------------------------------

cat > test_kokoro_streaming.py <<'PY'
from pathlib import Path

from kokoro_intel import (
    KokoroIntel,
    KokoroSentenceStreamer,
)


PROJECT = Path.home() / "hybrid-voice-agent"

MODEL = (
    PROJECT
    / "models"
    / "kokoro-82m-int8-ov"
)


print()
print("=" * 68)
print("       PINKY — KOKORO SENTENCE STREAMING TEST")
print("=" * 68)

engine = KokoroIntel(
    model_dir=MODEL,
    voice="af_heart",
    device="GPU",
)

streamer = KokoroSentenceStreamer(
    engine,
    speed=1.0,
    play_audio=True,
)

text = (
    "Hello, I am Pinky. "
    "I am running on your Intel Arc GPU. "
    "I can speak one sentence at a time. "
    "This is the foundation for real time voice responses."
)

streamer.speak(text)

print()
print("=" * 68)
print("✓ STREAMING TEST COMPLETE")
print("=" * 68)
PY


# ------------------------------------------------------------
# Run persistent test
# ------------------------------------------------------------

echo
echo "🧪 Running persistent-engine test..."
echo

python test_kokoro_persistent.py

echo
echo "============================================================"
echo "✓ KOKORO PERSISTENT + STREAMING PACKAGE READY"
echo "============================================================"
echo
echo "Run sentence streaming with:"
echo
echo "  python test_kokoro_streaming.py"
echo
