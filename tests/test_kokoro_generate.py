import os
import time
import numpy as np
import soundfile as sf
import openvino as ov

MODEL_DIR = "models/kokoro-82m-int8-ov"
MODEL_PATH = os.path.join(MODEL_DIR, "openvino_model.xml")
VOICE_PATH = os.path.join(MODEL_DIR, "voices", "af_heart.bin")

TEXT = "Hello, I am Pinky. Your Intel GPU powered voice assistant."

print("======================================")
print("   KOKORO INTEL GPU TEST")
print("======================================")

core = ov.Core()

print("\nDevices:", core.available_devices)

print("Reading model...")
model = core.read_model(MODEL_PATH)

print("Compiling on Intel GPU...")
start = time.time()
compiled = core.compile_model(model, "GPU")
print(f"Compiled in {time.time() - start:.2f}s")

# Load voice
print("\nLoading voice:")
print(VOICE_PATH)

voice = np.fromfile(VOICE_PATH, dtype=np.float32)

print("Voice values:", voice.shape)

# Inspect expected ref_s shape
ref_input = compiled.input("ref_s")

print("ref_s expected:", ref_input.partial_shape)

# Prepare input IDs.
#
# IMPORTANT:
# Kokoro's model expects phoneme/token IDs, not raw text.
# We first inspect the model configuration to determine the tokenizer.
#
print("\nModel configuration:")

import json

with open(os.path.join(MODEL_DIR, "config.json"), "r") as f:
    config = json.load(f)

print(json.dumps(config, indent=2)[:5000])

print("\n======================================")
print("GPU MODEL READY")
print("======================================")
print()
print("Text:", TEXT)
print()
print("The next step is the Kokoro phoneme/tokenizer pipeline.")
