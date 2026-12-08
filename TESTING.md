# Testing Pinky Flow

## Prerequisites

### Core (always needed)
```bash
pip install -e ".[assistant]"   # Flow alone needs only: pip install -e .
```

### Optional: D-Bus service + hotkey integration
```bash
pip install -e ".[dbus]"
# Or manually:
pip install dbus-python==1.3.1 PyGObject==3.52.0
```

### Optional: Clipboard insertion
```bash
# Wayland: wl-copy (usually pre-installed)
# X11: xclip or xsel
sudo apt install xclip  # Debian/Ubuntu
sudo dnf install xclip  # Fedora
```

---

## Test Levels

### Level 1: Unit Tests (No Hardware Needed)
Run the full test suite:
```bash
cd /home/sunny/pinky-
python -m pytest tests/ -v
```

Expected: 62 passing, 12 skipped (D-Bus optional)

---

### Level 2: Individual Components

#### Test audio capture
```bash
python3 << 'EOF'
from flow.audio.capture import AudioCapture
from config import INPUT_DEVICE, SAMPLE_RATE, CHANNELS, CHUNK_SIZE

capture = AudioCapture(
    device=INPUT_DEVICE,
    sample_rate=SAMPLE_RATE,
    channels=CHANNELS,
    blocksize=CHUNK_SIZE,
    max_seconds=5,
)

print("Recording for 5 seconds... speak into the microphone")
capture.start()
import time
time.sleep(5)
audio = capture.stop()

if audio is not None:
    print(f"✅ Captured {len(audio)} samples ({len(audio)/SAMPLE_RATE:.2f}s)")
else:
    print("❌ No audio captured")
EOF
```

#### Test STT (requires audio file)
```bash
python3 << 'EOF'
from flow.stt.faster_whisper import FasterWhisperSTT
import numpy as np

stt = FasterWhisperSTT()

# Use the test fixture
result = stt.transcribe("tests/fixtures/speech_en.wav")
print(f"Transcribed: {result}")
EOF
```

#### Test text insertion (clipboard)
```bash
python3 << 'EOF'
from flow.insert import get_inserter

inserter = get_inserter()
print(f"Using: {type(inserter).__name__}")

success = inserter.insert("Hello from Pinky Flow! 🎤")
print(f"Inserted: {success}")

# Check clipboard
import subprocess
result = subprocess.run(["xclip", "-selection", "clipboard", "-o"], 
                       capture_output=True, text=True)
print(f"Clipboard contains: {result.stdout}")
EOF
```

---

### Level 3: FlowController (Full Pipeline)

Test the state machine without D-Bus:

```bash
python3 << 'EOF'
from flow.controller import FlowController, State
import time

# Callbacks to see what's happening
def on_state(old, new):
    print(f"State: {old.value} → {new.value}")

def on_error(msg):
    print(f"❌ Error: {msg}")

def on_transcript(text):
    print(f"✅ Transcribed: {text}")
    # Text is now ready to insert

controller = FlowController(
    on_state_changed=on_state,
    on_error=on_error,
    on_transcript=on_transcript,
)

# Start recording
print("Starting... speak for 3-5 seconds, then press Enter to stop")
controller.start()

input("Press Enter to stop recording: ")
controller.stop()

# After stop(), on_transcript() will be called with the result
EOF
```

---

### Level 4: CLI Commands

If you have dbus-python installed, start the service:

```bash
# Terminal 1: Start the service (runs until you press Ctrl+C)
python -m flow.service

# Terminal 2: Send commands
pinky-flow state          # Check state (should be "idle")
pinky-flow start          # Begin recording
pinky-flow stop           # Stop and transcribe
pinky-flow toggle         # Start if idle, stop if recording
pinky-flow watch          # Watch for signals (Ctrl+C to exit)
```

If dbus-python is NOT installed:
```bash
# Just use the Python API directly (see Level 3 above)
# CLI is not available without D-Bus service running
```

---

### Level 5: Full E2E (With Hotkeys)

#### Desktop hotkey binding (manual for now)

**GNOME:**
1. Settings → Keyboard → Keyboard Shortcuts → Custom Shortcuts
2. Click "+" to add new
3. Name: `Pinky Toggle`
4. Command: `pinky-flow toggle`
5. Click "Set Shortcut" and press your preferred key combo (e.g., Super+Shift+D)
6. Click "Add"

**KDE Plasma:**
1. System Settings → Shortcuts → Custom Shortcuts → Edit → New Group
2. Name: `pinky`
3. Click "New" → "Command/URL"
4. Name: `Toggle`
5. Command: `pinky-flow toggle`
6. Set the shortcut
7. Apply

**Other desktops:**
- XFCE: Settings → Keyboard → Application Shortcuts → Add
- i3/sway: Add to `~/.config/i3/config`: `bindsym Super+Shift+d exec pinky-flow toggle`

Then press your hotkey to start recording!

---

## Release checks (Pinky Flow 1.0)

    .venv/bin/python scripts/release/preflight.py --network   # everything without hardware: tests, unit, desktop files, wheel, CVEs, arm64/amd64 wheels
    .venv/bin/python scripts/release/manual_validation.py     # interactive: GNOME, microphone, hotkey, first run, app insertion, snap

`--network` sends package names and versions to PyPI/OSV, nothing else. The manual script records only the verdicts you type, in `docs/release/validation/`. Snap builds: `docs/release/SNAP_BUILD.md`.

## Quick Start (Minimal Test)

No D-Bus, no hotkeys, just test the core:

```bash
cd /home/sunny/pinky-

# 1. Run unit tests
python -m pytest tests/ -v -k "not service"

# 2. Test audio capture + STT + insertion pipeline
python3 << 'EOF'
from flow.controller import FlowController

controller = FlowController(
    on_transcript=lambda text: print(f"✅ Result: {text}"),
    on_error=lambda msg: print(f"❌ {msg}"),
)

print("Starting in 2 seconds... speak into your mic")
import time
time.sleep(2)

controller.start()
print("Recording (5 seconds)")
time.sleep(5)
controller.stop()
print("Done!")
EOF
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "No mic found" | Check `python -m flow.audio.devices` to list available mics. Set `PINKY_INPUT_DEVICE` env var if needed. |
| Clipboard insertion fails | Install xclip/wl-copy: `sudo apt install xclip` |
| D-Bus service won't start | Missing dbus-python: `pip install -e ".[dbus]"` |
| Hotkey binding won't work | Portal not available on your desktop. Use CLI: `pinky-flow toggle` manually. |
| STT slow on first run | Faster-Whisper downloads model (~140MB). Be patient. |
| "No speech detected" | Speak clearly into the mic, or lower VAD_THRESHOLD in config.py |

---

## What to Expect

✅ **Working:**
- Audio capture (all devices)
- VAD silence trimming
- STT transcription (English, any accent)
- Text to clipboard
- State machine
- CLI commands

⏳ **Not yet implemented:**
- Portal keyboard insertion (slow; use clipboard instead)
- Text formatter/cleanup
- Ollama integration
- GUI
- Snap packaging

---

## Debug Mode

Enable debug output:

```bash
export PYDEVD_WARN_SLOW_RESOLVE_TIMEOUT=5
python -m flow.service  # Lots of debug output
```

Or run individual components with print statements (see Level 3 examples).

---

## Report Issues

If something breaks:
1. Run `python -m pytest tests/test_*.py -v`
2. If a test fails, include the output in your bug report
3. Include `python --version` and your OS/desktop environment
