import sounddevice as sd
import numpy as np
import torch
from silero_vad import load_silero_vad, get_speech_timestamps

SAMPLE_RATE = 16000

print("Loading VAD model...")
model = load_silero_vad()

print("VAD loaded.")
print("Speak for up to 10 seconds...")

audio = sd.rec(
    int(SAMPLE_RATE * 10),
    samplerate=SAMPLE_RATE,
    channels=1,
    dtype="float32"
)

sd.wait()

audio = np.squeeze(audio)

audio_tensor = torch.from_numpy(audio)

speech = get_speech_timestamps(
    audio_tensor,
    model,
    sampling_rate=SAMPLE_RATE
)

if not speech:
    print("No speech detected.")
else:
    print("\nSpeech detected:")

    for segment in speech:
        start = segment["start"] / SAMPLE_RATE
        end = segment["end"] / SAMPLE_RATE

        print(f"{start:.2f}s → {end:.2f}s")