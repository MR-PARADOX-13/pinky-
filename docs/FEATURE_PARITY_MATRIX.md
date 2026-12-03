# Feature parity matrix

Pinky's column is from this repository (2026-12-03, branch `pinky-flow`).
Competitor columns are from their own README / official docs on the same date
(sources in [COMPETITOR_ANALYSIS.md](COMPETITOR_ANALYSIS.md)).

**Pinky:** ✅ implemented and verified · 🟡 implemented, real-world check pending · 🟠 partial · ⬜ missing · 🔴 broken
**Others:** ✔ stated in their docs · ~ partial or limited (per their docs) · – not stated (may still exist) · ✘ stated as unsupported

| Area | Feature | Pinky | Wispr Flow | Handy | Vocalinux | OpenWhispr | Voxtype |
|---|---|---|---|---|---|---|---|
| **Platform** | Linux | ✅ GNOME 50 Wayland | – (not listed) | ~ "limited" Wayland | ✔ | ✔ | ✔ |
| | Other Linux desktops (X11, KDE, XFCE) | ⬜ untested | – | ~ | ✔ | – | ✔ |
| | Fully offline | ✅ | ✘ | ✔ | ✔ | ✔ local mode | ✔ |
| | No account | ✅ | ✘ | ✔ | ✔ | ✔ local mode | ✔ |
| | No telemetry (stated) | ✅ (and Intel's removed) | ✘ (opt-out training) | – | ✔ | ✔ | ✔ |
| **Speech** | Whisper engine | ✅ faster-whisper | cloud | ✔ whisper.cpp | ✔ several | ✔ | ✔ |
| | Parakeet / other engines | ⬜ | – | ✔ | ✔ | ✔ | ✔ many |
| | Voice activity detection / auto-stop | ✅ | – | ✔ | – | – | – |
| | GPU acceleration | 🔴 OpenVINO GPU fails on Arc 140V | n/a | ✔ | ✔ Vulkan, CUDA | ✔ Vulkan, CUDA, Metal | ✔ Vulkan, CUDA, ROCm |
| | Intel NPU | ⬜ | n/a | – | – | – | ✔ OpenVINO |
| | Languages | 🟠 English; others via large-v3-turbo, no picker | ✔ 100+ | ✔ | ✔ | ✔ | ✔ |
| | Live preview while speaking | ⬜ | – | – | – | – | – |
| | Whisper (quiet voice) | ⬜ untested | ✔ | – | – | – | – |
| **Input** | Toggle shortcut | ✅ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | Push-to-talk (hold) | ⬜ | ✔ | ✔ | ✔ | – | ✔ (compositor) |
| | Wayland shortcut without extra privileges | ✅ GNOME custom shortcut | n/a | ~ DE shortcut | ~ evdev in snap | – | ~ evdev needs `input` group |
| **Delivery** | Paste into focused app | 🟡 portal paste, apps untested | ✔ | ✔ wtype/dotool/ydotool | ✔ several tools / portal | ✔ | ✔ wtype/dotool/ydotool |
| | Clipboard restore | ✅ | – | – | – | – | – |
| | Password-field guard | 🟡 (GTK/Qt; Chromium needs a11y) | – | – | – | – | – |
| | Review before inserting | ✅ | – | – | – | – | – |
| **Text** | Auto punctuation and capitals | ✅ | ✔ | – | – | – | – |
| | Spoken punctuation | ✅ switch in Preferences; smart adds paragraphs, colon, noun detection | ✔ | – | ✔ | – | ✔ |
| | Filler removal | ✅ switch; always on in smart | ✔ | – | – | – | – |
| | Self-correction ("actually 3") | ✅ smart: numbers, times, weekdays, dates, names, "scratch that" | ✔ Backtrack | – | ~ "delete that" | – | – |
| | False-start removal | ✅ smart: repeated 2–6-word phrases | ~ (Light/Medium cleanup) | – | – | – | – |
| | Lists and paragraphs | ✅ smart: spoken markers, "new paragraph" | ✔ | – | – | – | – |
| | Cleanup levels (raw / light / smart) | ✅ Preferences, live preview | ✔ None/Light/Medium | – | – | – | – |
| | Writing styles per app | ⬜ | ✔ | – | – | – | – |
| | Protected spans + meaning guard (numbers, negations, names, code) | ✅ | – | – | – | – | – |
| | Original transcript recoverable | ✅ clipboard · 🟡 experimental in-place swap | – | – | – | – | – |
| | Custom vocabulary (recognition bias) | ✅ | ✔ | – | ~ (remote engine) | ✔ | – |
| | Replacements | ✅ (file) | – | – | – | – | ✔ |
| | Dictionary learns from corrections | ⬜ | ✔ | – | – | – | – |
| | Snippets | ⬜ | ✔ | – | – | – | – |
| | Local LLM cleanup (optional) | ⬜ | n/a (cloud) | ✔ | – | ✔ | ✔ via command |
| | External rewrite hook | ⬜ | – | ✔ | ✔ | – | ✔ |
| | Voice commands | ✅ 2 safe mode switches | ~ command mode | – | ✔ editing commands | ✔ agent mode | – |
| **App** | Main window | ✅ | ✔ | ✔ | ✔ settings | ✔ | ✘ (TUI) |
| | First-run setup | 🟡 | ✔ | – | ✔ installer | – | ✔ `setup` |
| | Model manager with verified downloads | ✅ | n/a | ✔ | ✔ checksums | ✔ | ✔ |
| | Recording indicator | ✅ headless Shell · 🟡 real session | ✔ | ~ overlay (off on Linux) | ✔ overlay | ✔ panel | ✔ OSD |
| | Indicator follows mic level | ✅ | – | – | – | – | ✔ waveform |
| | History | ⬜ | ✔ local | ✔ | – | ✔ | ~ meetings |
| | Dictionary / snippets editor | ⬜ | ✔ | – | – | ✔ dictionary | – |
| | Settings UI for all options | 🟠 formatting + privacy done; microphone, indicator still files/env | ✔ | ✔ | ✔ | ✔ | ~ TUI |
| | Usage statistics | ⬜ | – | – | – | – | – |
| | Per-app profiles | ⬜ | ✔ styles per category | – | – | – | – |
| | Meeting transcription | ⬜ (not planned) | – | – | – | ✔ | ✔ |
| **Developer** | Code symbols / casing by voice | ⬜ | – | – | – | – | – |
| | Safe terminal paste | ✅ Shift+Insert, no keystroke typing | – | ✔ Shift+Insert | – | – | – |
| **Packaging** | Snap | 🟡 yaml only, never built | n/a | – | ✔ edge | – | – |
| | .deb / .rpm | ⬜ | n/a | ✔ deb | ✔ | ✔ | ✔ |
| | AppImage / Flatpak / AUR | ⬜ | n/a | ✔ AppImage | ✔ all three | ✔ AppImage | ✔ AUR |
| | Uninstaller | ✅ | ✔ | – | – | – | – |
| **Project** | Licence | ⬜ none | proprietary | MIT | AGPL-3.0 | MIT | MIT |
| | Published benchmarks | ✅ `BENCHMARKS.md` | ✘ | – | – | – | ✔ realtime factors |
