import re
import subprocess
import unicodedata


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

        # Normalize Unicode.
        #
        # eSpeak NG can emit combining phonetic marks such as
        # U+0329 COMBINING VERTICAL LINE BELOW.
        # Kokoro's vocabulary does not contain these combining
        # characters, so remove them while preserving the base
        # phoneme.
        phonemes = unicodedata.normalize("NFC", phonemes)

        # Explicitly remove Kokoro-incompatible syllabic marker.
        phonemes = phonemes.replace("\u0329", "")

        # Remove any remaining Unicode combining marks that
        # are not part of Kokoro's phoneme vocabulary.
        phonemes = "".join(
            char
            for char in phonemes
            if not unicodedata.combining(char)
        )

        # Normalize whitespace.
        phonemes = re.sub(r"\s+", " ", phonemes)

        return phonemes.strip()
