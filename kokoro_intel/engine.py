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
