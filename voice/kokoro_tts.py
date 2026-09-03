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

    def _safe_chunks(self, text, max_chars=220):
        """
        Split long responses conservatively before Kokoro G2P.

        Kokoro's OpenVINO graph has a roughly 512-token/phoneme
        sequence limit. Character-based chunking is intentionally
        conservative because phonemization can expand text.
        """

        if not text or not text.strip():
            return []

        text = re.sub(r"\\s+", " ", text).strip()

        # Split normal sentences first.
        sentences = re.split(
            r"(?<=[.!?])\\s+",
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
