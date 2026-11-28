import time
import numpy as np
import sounddevice as sd
from openwakeword.model import Model

SAMPLE_RATE = 16000
CHUNK_SIZE = 1280

print("Loading wake-word model...")
model = Model(wakeword_models=["hey_jarvis"])

print("\n🎙️ Wake-word test started")
print("Say: Hey Jarvis")
print("Press Ctrl+C to stop.\n")

def callback(indata, frames, time_info, status):
    if status:
        print(status)

    audio = (indata[:, 0] * 32767).astype(np.int16)

    prediction = model.predict(audio)

    score = prediction.get("hey_jarvis", 0)

    if score > 0.1:
        print(f"\rHey Jarvis score: {score:.3f}", end="", flush=True)

    if score > 0.5:
        print("\n\n🚀 WAKE WORD DETECTED!\n")

try:
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=CHUNK_SIZE,
        callback=callback,
    ):
        while True:
            time.sleep(0.1)

except KeyboardInterrupt:
    print("\n\nStopped.")
