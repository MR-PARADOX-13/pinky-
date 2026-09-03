import json
import subprocess
import time
import numpy as np
import soundfile as sf
import openvino as ov

MODEL_DIR = "models/kokoro-82m-int8-ov"
VOICE_FILE = f"{MODEL_DIR}/voices/af_heart.bin"
OUTPUT = "kokoro_intel_test.wav"

TEXT = "Hello, I am Pinky. Your Intel GPU powered voice assistant."

# ------------------------------------------------------------
# Load configuration
# ------------------------------------------------------------
with open(f"{MODEL_DIR}/config.json", encoding="utf-8") as f:
    config = json.load(f)

vocab = config["vocab"]

# ------------------------------------------------------------
# Text -> eSpeak phonemes
# ------------------------------------------------------------
result = subprocess.run(
    ["espeak-ng", "--ipa=3", "-q", TEXT],
    capture_output=True,
    text=True,
    check=True,
)

phonemes = result.stdout

# Remove eSpeak-only formatting characters.
phonemes = phonemes.replace("\u200d", "").replace("\n", " ")

print("TEXT:")
print(TEXT)

print("\nPHONEMES:")
print(phonemes)

# ------------------------------------------------------------
# Phonemes -> Kokoro token IDs
# Kokoro expects boundary token 0 at both ends.
# ------------------------------------------------------------
unknown = sorted(set(ch for ch in phonemes if ch not in vocab))

if unknown:
    print("\n❌ Unknown Kokoro symbols:")
    for ch in unknown:
        print(repr(ch), f"U+{ord(ch):04X}")
    raise SystemExit(1)

token_ids = [vocab[ch] for ch in phonemes]

# Kokoro model uses boundary token 0.
input_ids = np.array(
    [[0, *token_ids, 0]],
    dtype=np.int64,
)

print("\nToken count:", len(token_ids))
print("Input shape:", input_ids.shape)

# ------------------------------------------------------------
# Load Kokoro voice embedding
# Each voice entry contains 256 float32 values.
# Kokoro uses a 256-dimensional reference style and internally
# splits it into two 128-dimensional components.
# ------------------------------------------------------------
voice = np.fromfile(VOICE_FILE, dtype=np.float32)

print("Voice values:", voice.size)

if voice.size % 256 != 0:
    raise RuntimeError(
        f"Unexpected voice size: {voice.size}. "
        "Expected a multiple of 256."
    )

voice_matrix = voice.reshape(-1, 256)

print("Voice matrix:", voice_matrix.shape)

# Select style according to input sequence length.
style_index = min(
    len(token_ids),
    voice_matrix.shape[0] - 1,
)

# Kokoro voice packs contain 256-D style vectors.
# First 128 dimensions -> decoder style
# Last 128 dimensions  -> predictor/prosody style
voice_matrix = voice.reshape(-1, 256)

# Kokoro selects the style vector based on phoneme length.
style_index = min(
    len(token_ids),
    voice_matrix.shape[0] - 1,
)

ref_s = voice_matrix[style_index].reshape(
    1, 256
).astype(np.float32)

speed = np.array([1.0], dtype=np.float32)

print("Selected style index:", style_index)
print("ref_s shape:", ref_s.shape)
print("speed shape:", speed.shape)

# ------------------------------------------------------------
# OpenVINO Intel GPU
# ------------------------------------------------------------
core = ov.Core()

print("\nAvailable devices:")
print(core.available_devices)

print("\nCompiling Kokoro for Intel GPU...")

start = time.perf_counter()

model = core.read_model(
    f"{MODEL_DIR}/openvino_model.xml"
)

compiled = core.compile_model(
    model,
    "GPU",
)

compile_time = time.perf_counter() - start

print(f"✓ Model compiled in {compile_time:.2f}s")

# ------------------------------------------------------------
# Inspect model inputs
# ------------------------------------------------------------
print("\nMODEL INPUTS:")

for inp in compiled.inputs:
    print(
        inp.get_any_name(),
        inp.get_partial_shape(),
        inp.get_element_type(),
    )

# ------------------------------------------------------------
# Run inference
# ------------------------------------------------------------
print("\n🚀 Running Kokoro on Intel Arc GPU...")

start = time.perf_counter()

request = compiled.create_infer_request()

request.infer({
    "input_ids": input_ids,
    "ref_s": ref_s,
    "speed": speed,
})

inference_time = time.perf_counter() - start

# ------------------------------------------------------------
# Get waveform
# ------------------------------------------------------------
output = request.get_output_tensor(0).data

audio = np.asarray(output).squeeze().astype(np.float32)

print("\nOUTPUT:")
print("Samples:", len(audio))
print("Duration:", f"{len(audio) / 24000:.2f}s")
print("Inference:", f"{inference_time:.3f}s")
print("RTF:", f"{inference_time / (len(audio) / 24000):.3f}")

# ------------------------------------------------------------
# Save
# ------------------------------------------------------------
sf.write(
    OUTPUT,
    audio,
    24000,
)

print(f"\n✓ Saved: {OUTPUT}")
print("\n🔊 Playing...")

subprocess.run(
    ["aplay", OUTPUT],
    check=False,
)

print("\n======================================")
print("✓ KOKORO INT8 + OPENVINO + INTEL GPU")
print("======================================")
