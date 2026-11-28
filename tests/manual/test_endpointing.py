"""
Manual end-of-speech check with your own voice. From the repo root:

    PYTHONPATH=. .venv/bin/python tests/manual/test_endpointing.py [silence_seconds]

Start talking within 5 s. Recording should stop by itself ~silence_seconds
after you finish (default 1.0), and the transcript should include your last
word. Run it once more and stay quiet: it should report no_speech.
Nothing is saved to disk.
"""

import sys
import time

from faster_whisper import WhisperModel

from flow.audio.capture import AudioCapture
from flow.audio.vad import Endpointer, trim_silence

silence_seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0

print("Loading Whisper base...")
model = WhisperModel("base", device="cpu", compute_type="int8")

capture = AudioCapture(
    endpointer=Endpointer(silence_seconds=silence_seconds, no_speech_seconds=5.0),
    max_seconds=30,
)

print(f"\n🎤 Speak a sentence now. Auto-stop after {silence_seconds}s of silence.")
capture.start()
while capture.recording:
    time.sleep(0.05)
stopped_at = time.perf_counter()

audio = capture.stop()
print(f"stopped: reason={capture.stop_reason}, recorded {capture.duration(audio):.2f}s")

speech = trim_silence(audio)
if speech is None:
    sys.exit("No speech detected (expected if you stayed quiet).")

segments, info = model.transcribe(speech, beam_size=5, language="en")
text = " ".join(s.text.strip() for s in segments)
print(f"kept {len(speech) / 16000:.2f}s of speech, transcribed in {time.perf_counter() - stopped_at:.2f}s")
print(f"transcript: {text!r}")
print("\nCheck: does the transcript end with the last word you said?")
