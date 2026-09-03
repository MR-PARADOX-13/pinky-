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
