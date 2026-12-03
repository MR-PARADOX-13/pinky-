# Competitor analysis

Researched 2026-12-03 from each project's own README and LICENSE file (or, for
Wispr Flow, its official site and help center). Third-party listings disagreed
with the primary sources on licences and features more than once, so only
primary sources are used here. "Not stated" means the source doesn't say; it
does **not** mean the feature is absent. Re-check before quoting: these
projects change quickly.

Feature-by-feature comparison: [FEATURE_PARITY_MATRIX.md](FEATURE_PARITY_MATRIX.md).

## Summary

| | Wispr Flow | Handy | Vocalinux | OpenWhispr | Voxtype | **Pinky Flow** |
|---|---|---|---|---|---|---|
| Role for us | Product/UX benchmark | Engineering benchmark | Closest Linux peer | Feature benchmark | Linux performance benchmark | |
| Licence | Proprietary | MIT | **AGPL-3.0** | MIT | MIT | **none yet** |
| Stack | Native apps | Tauri (Rust + web UI), whisper.cpp | Python + GTK | Electron + React, whisper.cpp, sherpa-onnx | Rust, whisper.cpp, ONNX Runtime | Python + GTK 4/libadwaita, faster-whisper, GNOME Shell extension |
| Linux | Not listed (Mac, Windows, iPhone, Android) | Yes ("limited" Wayland) | Linux only | Yes | Linux first, also macOS | Linux only (GNOME first) |
| Offline | **No** ("transcription requires an internet connection") | Yes | Yes (cloud engines optional) | Local or cloud (BYOK, paid tiers) | Yes | Yes, no network after model download |
| Text intelligence | Strongest: Backtrack, filler cleanup levels, lists, dictionary auto-learn, snippets, styles | LLM post-process + script hook | Spoken punctuation/commands, script hook | Custom dictionary, cleanup pass (undescribed), AI agents | Spoken punctuation, replacements, external post-process command | Deterministic formatter with protected spans; vocabulary + replacements + fuzzy correction |

## Wispr Flow (benchmark for the experience)

Sources: <https://wisprflow.ai/features>, <https://wisprflow.ai/pricing>,
<https://docs.wisprflow.ai/articles/2772472373-what-is-flow>,
<https://docs.wisprflow.ai/articles/5373093536-how-do-i-use-smart-formatting-backtrack>.

- **Platforms:** Mac, Windows, iPhone, Android. Linux is not listed.
- **Cloud only:** "transcription requires an internet connection". An "Improve the model for everyone" setting decides whether dictation text stays on their servers; model training is opt-out. SOC 2 Type II / ISO 27001.
- **Text intelligence (the part to learn from):**
  - *Backtrack*: explicit triggers ("actually", "scratch that", "never mind"); "Let's do coffee at 2 actually 3" → "Let's do coffee at 3". Their own help page admits the failure modes: it removes words you meant to keep, or ignores clear corrections.
  - *Auto Cleanup levels*: None, Light (default: fillers and grammar), Medium (edits for clarity and conciseness).
  - *Lists* from "1. … 2. …" or "first… second…".
  - *Spoken punctuation* ("comma", "new paragraph"); auto punctuation on by default.
  - *Personal dictionary* that learns when you correct a spelling, plus manual entries.
  - *Snippets*: speak a cue, the full formatted text is pasted.
  - *Styles*: Formal / Casual / Very casual / Excited per destination category (work messages, email, other); English and desktop only.
  - Works when whispering; 100+ languages.
- **Interaction:** push-to-talk (hold the shortcut) plus hands-free.
- **Pricing:** Free with a weekly allowance and dictionary word limit; Pro $12/month billed annually ($15 monthly); higher team tiers.
- **No published latency or accuracy numbers** ("4× faster than typing").

**What Pinky takes from it:** the *shape* of the experience — cleanup levels, Backtrack, lists, a dictionary that learns from corrections, snippets, per-context styles, push-to-talk. **Where Pinky differs on purpose:** everything offline and on-device, no account, nothing kept anywhere but the user's disk, every edit explainable and reversible.

## Handy (cjpais/Handy) — MIT

Source: <https://github.com/cjpais/Handy> (README, LICENSE).

- Tauri desktop app with tray; Windows, macOS, Linux. Whisper (ggml/whisper.cpp) and Parakeet models, Silero VAD.
- Hold-to-record, toggle, or both. On Wayland the in-app shortcut doesn't work; you bind `handy --toggle-transcription` (or a signal) as a desktop shortcut.
- Text input on Linux: wtype / dotool / ydotool, default paste via Shift+Insert with clipboard and primary selection. README calls Wayland support "limited"; Ubuntu 26.04 needs ydotool.
- Post-processing: optional LLM step (provider not stated) and a transcription hook (an executable, stdin → stdout).
- History is kept (location not stated). Recording overlay, off by default on Linux, and the README notes it can steal focus.
- Installs: .deb, AppImage, Homebrew, winget.

**Takeaways:** the transcription-hook idea (any executable can rewrite text) is a clean, safe extension point; Shift+Insert with both selections is the same choice Pinky made. Pinky's portal paste and Shell-chrome indicator avoid two of Handy's stated Linux problems (input tools needing extra setup, overlay focus stealing).

## Vocalinux (jatinkrmalik/vocalinux) — AGPL-3.0

Source: <https://github.com/jatinkrmalik/vocalinux> (README, LICENSE).

- Python + GTK, Linux only (Ubuntu 24.04+, Debian 12+, Fedora 42+, Arch, openSUSE).
- Engines: whisper.cpp (default, Vulkan on AMD/Intel/NVIDIA), OpenAI Whisper (CUDA), faster-whisper, VOSK, Parakeet (sherpa-onnx); optional remote HTTP engines, off by default.
- Text input: xdotool (X11), IBus, wtype, ydotool, clipboard; the snap uses the RemoteDesktop portal. Push-to-talk (Right Alt) or toggle; the snap reads keys through evdev.
- Spoken punctuation and commands ("new line", "delete that", "capitalize"); post-processing script hook.
- Tray, settings window, floating overlay, CLI. Pinned model checksums; disables onnxruntime telemetry.
- Installs: script, AppImage, .deb/.rpm, AUR, PyPI, Snap (edge), Flatpak (not on Flathub), Nix.
- Stated limits include KDE portal case errors and no auto-update for .deb/.rpm.

**Takeaways:** the closest peer in stack and audience; proves Vulkan whisper.cpp on Intel/AMD is practical, and an IBus input path is worth evaluating for apps where paste is wrong. **Licence:** AGPL-3.0 — **do not copy code** (Pinky has no licence yet, and AGPL would bind it). Ideas only.

## OpenWhispr (OpenWhispr/openwhispr) — MIT

Source: <https://github.com/OpenWhispr/openwhispr> (README, LICENSE).

- Electron 41 + React + TypeScript, better-sqlite3; macOS, Windows, Linux.
- Local Whisper / Parakeet and others via whisper.cpp and sherpa-onnx; GPU on Metal, CUDA, Vulkan. Cloud transcription and LLMs with your own keys; paid cloud tiers.
- Custom dictionary, notes, meeting transcription with speaker identification, history, public API and MCP server.
- "No data collection, no telemetry." Wayland input method not stated.
- Installs: AppImage, .deb, .rpm, tar.gz, Homebrew.

**Takeaways:** shows the "notes + history + meetings" direction, and that a local SQLite store is enough for history. Electron is the opposite of Pinky's low-idle-cost goal; Pinky stays native.

## Voxtype (peteonrails/voxtype) — MIT

Source: <https://github.com/peteonrails/voxtype> (README, LICENSE).

- Rust daemon + CLI/TUI, Waybar/polybar status, floating waveform OSD; Linux first, macOS too.
- Widest engine list: Whisper, Parakeet, Moonshine, SenseVoice, Paraformer, Dolphin, Omnilingual, Cohere Transcribe, OpenVINO Whisper; Vulkan, CUDA, ROCm, Metal, MIGraphX; **OpenVINO for the Intel NPU**.
- Published speed: base.en ~7× realtime on CPU and ~35× with Vulkan on an RX 6800; large-v3 ~1× CPU, ~5× Vulkan; a Cohere model "9-11× realtime" on Zen 4.
- Hotkeys via compositor bindings to `voxtype record start/stop/toggle`, evdev fallback (needs the `input` group). Typing via wtype → dotool → ydotool → clipboard; notes wtype fails on GNOME/KDE.
- Spoken punctuation, replacements table, post-process command (e.g. an Ollama model).
- "Local by default. No cloud. No subscription. No telemetry." Installs: AUR, .deb, .rpm, Homebrew.

**Takeaways:** the performance benchmark to beat on Linux, and proof that OpenVINO NPU inference for Whisper is reachable — the most relevant lead for this Lunar Lake laptop. Its evdev path needs the `input` group, a security trade-off Pinky avoids with the GNOME shortcut / portal.

## FlowVoice

No public repository found (searched 2026-12-03). A third-party directory describes it as a Mac (Apple Silicon) dictation app; that is unverified. Not used as a benchmark until a primary source exists.

## Where Pinky is already ahead

- **Wayland on GNOME without extra input tools or the `input` group:** portal paste, with a one-time permission and a restored clipboard.
- **Password-field guard** (AT-SPI). No competitor source mentions one.
- **Native GNOME Shell indicator** drawn as Shell chrome: never takes focus, follows the real mic level, reports how the text arrived, and is tested in a real headless Shell.
- **Deterministic formatter with protected spans** (URLs, paths, code, flags, identifiers are never altered).
- **Pinned, hash-checked model downloads** (Vocalinux does this too).
- **Measured, published privacy fixes** (OpenVINO telemetry found and disabled; transcripts never logged).

## Where Pinky is behind

1. Text intelligence: no Backtrack, lists, paragraphs, snippets, styles, cleanup levels or learning dictionary (Wispr).
2. Engines and acceleration: one production engine (faster-whisper CPU); no Vulkan, no Parakeet, no working Intel GPU/NPU path (Voxtype, Vocalinux, Handy).
3. Push-to-talk (hold) is missing; toggle only.
4. App experience: no history, dashboard, dictionary editor or settings UI for existing features.
5. Packaging: snap never built; no .deb, AppImage, AUR or Flatpak.
6. Desktops: GNOME only.
7. No licence file, so nobody can legally reuse or redistribute Pinky yet.

## Licence rules for reuse

- **MIT (Handy, OpenWhispr, Voxtype):** code may be reused with the copyright notice and licence text kept, once Pinky has a compatible licence. Prefer re-implementing small things from the idea.
- **AGPL-3.0 (Vocalinux):** no code reuse.
- **Wispr Flow:** proprietary; product ideas only, no copying of text, names or assets.
- Nothing has been copied into Pinky so far.
