"""
Manual microphone check (real hardware). Run from the repo root:

    PYTHONPATH=. .venv/bin/python tests/manual/test_capture.py [device-name-or-index]

Press ENTER to stop. To test disconnect handling, unplug a USB/Bluetooth
mic while recording: the script should report reason=disconnected and keep
the audio captured before the unplug. Nothing is saved to disk.
"""

import sys
import threading

import numpy as np

from flow.audio.capture import AudioCapture, MicrophoneError, list_input_devices

device = sys.argv[1] if len(sys.argv) > 1 else None
if device is not None and device.isdigit():
    device = int(device)

for d in list_input_devices():
    print(("* " if d["is_default"] else "  ") + f"{d['index']:>3} {d['name']} [{d['host_api']}]")

capture = AudioCapture(device=device, max_seconds=60)

try:
    capture.start()
except MicrophoneError as error:
    sys.exit(f"FAIL: {error}")

print(f"\nRecording from {device or 'default'} (60 s limit). Speak, then press ENTER...")
done = threading.Event()
threading.Thread(target=lambda: (input(), done.set()), daemon=True).start()
while not done.wait(0.2) and capture.recording:
    pass

audio = capture.stop()
print(f"reason={capture.stop_reason} overflows={capture.overflows}")

if audio is None:
    sys.exit("FAIL: no audio captured")

print(f"captured {capture.duration(audio):.2f}s  rms={np.sqrt(np.mean(audio ** 2)):.4f}  peak={np.abs(audio).max():.3f}")
print("PASS" if np.abs(audio).max() > 0.01 else "WARN: audio is near-silent; check the mic is not muted")
