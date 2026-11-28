import json
import subprocess
import unicodedata

MODEL_DIR = "models/kokoro-82m-int8-ov"

with open(f"{MODEL_DIR}/config.json", encoding="utf-8") as f:
    config = json.load(f)

vocab = config["vocab"]

text = "Hello, I am Pinky. Your Intel GPU powered voice assistant."

result = subprocess.run(
    ["espeak-ng", "--ipa=3", "-q", text],
    capture_output=True,
    text=True,
    check=True,
)

phonemes = unicodedata.normalize("NFC", result.stdout.strip())

print("TEXT:")
print(text)

print("\nESPEAK PHONEMES:")
print(phonemes)

print("\nVOCABULARY CHECK:")
unknown = []

for char in phonemes:
    if char not in vocab and char not in unknown:
        unknown.append(char)

if unknown:
    print("❌ Unknown symbols:")
    for char in unknown:
        print(repr(char), "U+" + f"{ord(char):04X}")
else:
    print("✓ Every phoneme character exists in Kokoro vocabulary")

print("\nMAPPED TOKENS:")
for char in phonemes:
    if char in vocab:
        print(repr(char), "->", vocab[char])
    else:
        print(repr(char), "-> UNKNOWN")
