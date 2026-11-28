# Pinky Flow — Target Architecture

Status: **proposal, awaiting approval**. No code has been written.

## 1. Principles

1. **Dictation is the product.** It runs with no network, no Ollama, no API key and no account.
2. **One engine, many front-ends.** A single `pinky.flow` engine serves the GUI, the hotkey, the CLI and the existing agent.
3. **Extend, don't fork.** Existing modules are generalised in place: `VoiceListener` → capture backend, `SpeechToText` → STT backend, `OllamaModel` → cleanup backend. The agent (`main.py`, orchestrator, router, Kokoro) keeps working unchanged.
4. **Dictation and commands are separate pipelines with separate triggers.** Dictated text never reaches a tool.
5. **Mic open only while the user is dictating.** There's a hard maximum recording length.

## 2. Process model

```
┌───────────────────────── pinky-flow (user session process) ─────────────────────────┐
│  D-Bus service  io.github.pinky.Flow   (Start / Stop / Cancel / Toggle / State)      │
│                                                                                      │
│  Hotkeys ──► Controller (state machine) ──► Capture ──► VAD ──► STT ──► TextProc     │
│ (portal)      idle→recording→processing                                │            │
│                    →inserting→idle                                     ▼            │
│                                                     Mode 1: Basic formatter          │
│                                                     Mode 2: Ollama cleanup (opt.)    │
│                                                     Mode 3: PinkyOrchestrator        │
│                                                                        │            │
│                                       Inserter ◄───────────────────────┘            │
│                         (portal type/paste │ clipboard+notify │ copy button)         │
│                                                                                      │
│  ModelManager   Settings (XDG)   History (opt-in, local)   HW probe (OpenVINO)       │
└──────────────────────────────────────────────────────────────────────────────────────┘
        ▲ D-Bus                                   ▲ D-Bus
   GTK4/Libadwaita window + floating indicator    `pinky-flow toggle` CLI (fallback for
                                                   desktop custom-shortcut binding)
```

The STT model stays loaded in one long-lived process, so the model isn't reloaded per utterance. If the UI is closed, the engine runs on in the background with a tray or notification presence. The idle cost target is no audio stream and no inference, only a sleeping D-Bus loop. Measured in Phase 15.

## 3. Package layout (new code under `flow/`, existing tree untouched except noted)

```
flow/
  controller.py        state machine, cancellation, max-duration watchdog
  audio/capture.py     AudioCapture: devices, start/stop/cancel, ring buffer  (generalises voice/listener.py)
  audio/vad.py         SileroVAD wrapper over faster_whisper.vad (ONNX, no torch)
  stt/base.py          STTBackend protocol: load(), transcribe(audio, lang) -> Transcript
  stt/faster_whisper.py   (moves logic of voice/stt.py; voice/stt.py becomes a thin shim)
  stt/openvino.py      OpenVINO GenAI WhisperPipeline (Phase 11)
  text/basic.py        deterministic formatter
  text/smart.py        Ollama cleanup with strict diff guard
  text/router.py       complexity-aware choice: deterministic → small local → larger local
  insert/base.py       Inserter protocol
  insert/portal.py     xdg-desktop-portal RemoteDesktop (keyboard) + Clipboard
  insert/x11.py        XTest via python-xlib (X11 sessions only)
  insert/clipboard.py  GDK clipboard / wl-copy / xclip, notification fallback
  hotkeys/portal.py    xdg-desktop-portal GlobalShortcuts
  hotkeys/dbus_cli.py  `pinky-flow toggle` for desktop custom shortcuts
  models/manager.py    catalog, download, sha256 verify, delete, switch
  hw/probe.py          ov.Core().available_devices + fallback policy
  settings.py          XDG config (TOML), schema-validated
  ui/                  GTK4 + Libadwaita app, preferences, model page, indicator
  service.py           D-Bus service + entry point `pinky-flow`
```

Existing files touched (Phase 2+, small and backward-compatible):

- `config.py`: add the missing constants, derive data dirs from XDG / `$SNAP_USER_DATA`.
- `voice/stt.py`: delegate to `flow/stt/faster_whisper.py`.
- `voice/listener.py`: delegate to `flow/audio/capture.py`.
- `models/ollama.py`: optional `system_prompt` and `host`, availability check.
- `core/permissions.py`: pluggable confirm callback.
- `tools/linux.py`: argv execution without shell, strict allowlist.

## 4. Pipelines

**Mode 1 — Instant (default).** Capture → VAD trim (keep 300 ms pad after the last speech so final words aren't cut) → faster-whisper (`vad_filter`, language from settings or auto) → `text/basic.py` → Inserter.

**Mode 2 — Smart.** Same as Mode 1, then `text/smart.py`:
- `OllamaModel` on `localhost:11434` with a fixed cleanup prompt and temperature 0.
- Timeout of 4 s (tunable).
- **Diff guard**: if the output changes content words, numbers, URLs or code spans beyond punctuation/casing/filler words, discard it and use the Basic result.
- Any failure (no Ollama, model missing, timeout) falls back to Basic silently, with a status note in the UI.

**Mode 3 — Command.** A *separate* hotkey or an explicit spoken prefix ("Pinky command …") given **at the start** of a command-mode capture → STT → intent match against registered skills (`SkillManager`) → `PermissionManager` confirmation in the UI → execute. Unknown intent → `PinkyOrchestrator.process()` as a chat answer, never as a shell command. Dictation-mode text is never inspected for commands.

**Basic formatter rules (deterministic, all reversible, unit-tested):**
- Whitespace normalisation.
- Sentence-initial capitalisation.
- Terminal punctuation if missing.
- Collapse exact immediate word repeats ("the the") **only** for non-numeric, non-code tokens.
- Optional removal of the filler set {um, uh, erm}.
- Spoken-punctuation commands ("new line", "comma", "full stop") — only when enabled.
- Spans matching URL / path / `snake_case` / `camelCase` / backtick / `--flag` patterns are frozen and never altered.

Whisper already outputs punctuation and casing, so this layer stays light.

## 5. Text insertion strategy

Order tried at runtime, first success wins. The method used is shown in the UI.

| # | Method | Works on | Confinement |
|---|--------|----------|-------------|
| 1 | **xdg-desktop-portal RemoteDesktop** — keyboard emulation. For ASCII-safe text, type keysyms. For non-ASCII (Telugu), set the clipboard, then send Ctrl+V (Ctrl+Shift+V for focused terminals, user-configurable). The user approves once; a restore token persists the grant. | GNOME, KDE Wayland; X11 via portal backends | Strict-confinement friendly (portal) |
| 2 | **XTest** (python-xlib) | X11 sessions, XWayland windows | Needs `x11` plug |
| 3 | **Clipboard only** + notification "Copied — press Ctrl+V" | Everywhere | Strict |
| 4 | Copy button in the window and indicator | Everywhere | Strict |
| opt | ydotool (uinput) | Any compositor | **Not available in the strict snap.** Documented for non-snap installs only, never default. |

Never used:
- xdotool on Wayland, because it only reaches XWayland windows.
- Shell commands built from the transcript, because the text is never interpolated into a command line.

Wayland clipboard caveat: a client can only set the selection when it has a recent input serial. Pinky's window usually doesn't have focus, so the portal Clipboard interface (tied to the RemoteDesktop session) is the primary route. `wl-copy` (outside the snap) is the secondary one. This is the riskiest part of the product and is a **Phase 6 spike with a go/no-go per desktop**.

## 6. Global shortcuts

1. **xdg-desktop-portal GlobalShortcuts.** Supported on KDE Plasma and on GNOME (GNOME 48+, this machine has 50.1). The user confirms or edits the binding in the system dialog, which handles conflicts there.
2. **Fallback: desktop custom shortcut → `pinky-flow toggle`.** The command talks to the service over D-Bus. The first-run wizard offers to explain how to bind it for GNOME/KDE/XFCE.
3. **Last resort:** a button in the floating indicator, or the tray.

Push-to-talk (hold-to-record) needs key release events. The portal reports `Activated`/`Deactivated`, so hold-to-talk is possible where the backend sends `Deactivated`. Otherwise the default is press-to-toggle, with the VAD auto-stop as an option.

## 7. Data and privacy

| Data | Location | Default |
|------|----------|---------|
| Settings | `$XDG_CONFIG_HOME/pinky/flow.toml` (snap: `$SNAP_USER_DATA/.config`) | — |
| Models | `$XDG_DATA_HOME/pinky/models/<backend>/<name>` (snap: `$SNAP_USER_COMMON` so models survive refreshes without being copied per revision) | Downloaded only after user confirms size |
| History | `$XDG_DATA_HOME/pinky/history.sqlite` | **Off** |
| Audio | RAM only | **Never written**. Opt-in debug save only. |
| Network | Model downloads (user-initiated), Ollama on localhost | Offline-only toggle blocks everything except localhost |
| Telemetry | none | none |

## 8. Adaptive processing (Mode 2 router)

```
needs only punctuation/casing         → basic.py (no LLM)
grammar fix requested, ≤ 60 words     → small local model (e.g. gemma3:1b / qwen2.5:1.5b if installed)
"rewrite/formal/summarise" requested  → larger installed local model
voice command                         → SkillManager / PinkyOrchestrator
```
Model names come from `ollama list` at runtime. Nothing is pulled automatically. OpenRouter is **never** in the dictation path.

## 9. Snap design (summary — details in audit §7)

- `base: core24`, `confinement: strict`, gnome extension for GTK4/Libadwaita.
- Plugs: `audio-record`, `audio-playback`, `desktop`, `desktop-legacy`, `wayland`, `x11`, `network` (downloads + localhost Ollama), `opengl` (GPU device access for OpenVINO).
- Optional plug later: `hardware-observe` only if probing needs it.
- The NPU (`/dev/accel`) may not be reachable under strict confinement. If not, NPU support is documented as non-snap only, and confinement is not weakened.
- No models, no Ollama, no torch in the snap.
