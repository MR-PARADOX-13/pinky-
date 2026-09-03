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
