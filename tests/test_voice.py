import sounddevice as sd
import numpy as np
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000
RECORD_SECONDS = 5

print("Loading Whisper...")
model = WhisperModel("base", device="cpu", compute_type="int8")

print("Speak now...")
audio = sd.rec(
    int(RECORD_SECONDS * SAMPLE_RATE),
    samplerate=SAMPLE_RATE,
    channels=1,
    dtype="float32"
)
sd.wait()

print("Processing...")

audio = np.squeeze(audio)

segments, info = model.transcribe(audio)

text = " ".join(segment.text for segment in segments)

print("\nYou said:")
print(text)