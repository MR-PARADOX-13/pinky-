# Pinky Flow — product roadmap and audit

Audit date: 2026-12-03, branch `pinky-flow` (commit `9b3dbe8` plus this phase).
Scope: Pinky Flow only (`flow/`, `gnome-extension/`, `scripts/flow/`, `snap/`,
`packaging/`). The Pinky chat assistant in the same repository (`core/`,
`tools/`, `voice/`, `kokoro_intel/`) is out of scope.

This builds on [`RELEASE_PROGRESS.md`](RELEASE_PROGRESS.md) (the v1.0
tracker) and [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) (the
original phases). It does not repeat their detail.

**Status legend**

| | Meaning |
|---|---|
| ✅ Implemented | Built, tested automatically, and seen working on this machine |
| 🟡 Unverified | Built and unit-tested, but the real-world check needs a person, hardware or root |
| 🟠 Partial | Some of it exists; what's missing is listed |
| ⬜ Missing | Not built |
| 🔴 Broken | Exists but does not work |
| 🧹 Debt | Works, but costs maintenance or blocks later work |

## 1. Feature audit

### Core dictation

| Feature | Status | Evidence / gap |
|---|---|---|
| Microphone capture, max duration, disconnect handling | ✅ code · 🟡 hardware | `flow/audio/capture.py`, `tests/test_capture.py`. USB/Bluetooth unplug mid-recording not tried (`tests/manual/test_capture.py`) |
| Voice activity detection, auto-stop | ✅ code · 🟡 your voice | `flow/audio/vad.py`, fixture speech tests. Endpointing on a real voice: `tests/manual/test_endpointing.py` |
| Offline speech recognition (faster-whisper CPU, int8) | ✅ | Default engine; `docs/BENCHMARKS.md` |
| Engine registry + fallback (CUDA, OpenVINO CPU/GPU) | ✅ CPU · 🔴 OpenVINO GPU on Arc 140V | GPU path falls back to CPU (`docs/BENCHMARKS.md`). No NPU engine |
| Automatic punctuation | ✅ | Whisper's own output, plus `flow/text/basic.py` sentence casing and end punctuation |
| Spoken punctuation ("comma", "new line") | 🟠 | Implemented in `flow/text/basic.py`, **off** (`ENABLE_SPOKEN_PUNCTUATION = False` in `config.py`), no UI switch |
| Filler-word removal | 🟠 | Implemented, **off** (`ENABLE_FILLER_REMOVAL = False`), no UI switch |
| Custom vocabulary + fuzzy correction | ✅ | `flow/vocabulary.py`, `vocabulary.txt`; edited as a text file only |
| Replacement map | ✅ | `flow/replacements.py`, `replacements.txt`; text file only |
| Languages | 🟠 | English pinned (`WHISPER_LANGUAGE = "en"`). Others only via `large-v3-turbo`; no language picker; Telugu accuracy unmeasured |
| Live transcription preview | ⬜ | Recognition runs once after you stop; no streaming |

### Delivery

| Feature | Status | Evidence / gap |
|---|---|---|
| Clipboard mode | ✅ | Default |
| Insert mode (portal paste, clipboard restore, password guard) | ✅ code · 🟡 apps | Every app cell in `TEXT_INSERTION_COMPATIBILITY.md` is "not tested"; the permission dialog needs a person |
| Review mode | ✅ | Window and indicator show the text with Copy |
| Voice commands | ✅ | Two allowlisted mode switches only; nothing executed from speech |
| Delivery feedback (`Delivered` signal) | ✅ | Indicator and tests, 2026-12-03 |

### Desktop integration

| Feature | Status | Evidence / gap |
|---|---|---|
| D-Bus service + systemd user unit | ✅ | Crash recovery checked on the real unit 2026-12-03: SIGKILL → restarted in ~2 s, back on D-Bus, `NRestarts=1` |
| Global shortcut (GNOME custom shortcut) | ✅ | `setup-hotkey` with conflict detection |
| Global shortcut (GlobalShortcuts portal) | 🟡 | Off (`HOTKEY_ENABLE_PORTAL = False`) until `tests/manual/test_portal_hotkey.py` passes |
| GNOME Shell indicator (10 states, mic level, settings) | ✅ headless shell · 🟡 real session | 12 tests in a real headless GNOME Shell 50. Real desktop needs a log out/in (code is cached per login) |
| Install scripts | ✅ | Sandbox round-trip test `tests/test_install_scripts.py` |
| Uninstall | ✅ | `scripts/flow/uninstall.sh` (new); keeps other shortcuts; `--purge` for settings/models |
| Snap (`pinky-ai`, strict) | 🟡 yaml only | Never built: snapcraft/LXD need root. Indicator can't ship inside a snap |
| GNOME X11, KDE, XFCE | ⬜ | Only GNOME 50 Wayland is available here (`PHASE14_COMPATIBILITY_MATRIX.md`) |

### App (GTK 4 / libadwaita)

| Feature | Status | Evidence / gap |
|---|---|---|
| Main window (start/stop, mode, last transcript, errors) | ✅ | `flow/ui/window.py` |
| First-run setup | 🟡 | Rendered in Xvfb; never clicked through by a person |
| Model management (download, verify, delete, switch, import) | ✅ | Pinned sha256; byte-level resume not demonstrated |
| Preferences | 🟠 | Shortcut status, file buttons for vocabulary/replacements, models. No microphone picker, no formatting switches, no indicator settings |
| Microphone choice | 🟠 | `PINKY_INPUT_DEVICE` environment variable only |
| Light / dark theme | ✅ | libadwaita follows the system |
| Home dashboard | ⬜ | |
| Dictation history | ⬜ | **Conflicts with the current privacy promise** ("never saved to disk", `PRIVACY.md`). Must be opt-in, off by default, with retention and a clear-all |
| Personal dictionary editor | 🟠 | Vocabulary and replacements exist as text files; no in-app editor |
| Voice snippets | ⬜ | |
| Usage / performance statistics | ⬜ | Must stay local; no telemetry |
| Indicator customisation with live preview | 🟠 | `~/.config/pinky/indicator.json` (documented); no UI |
| Application-specific profiles | ⬜ | AT-SPI focus code exists (`flow/insert/focus.py`) and could identify the app |
| Developer mode | ⬜ | |

### Release

| Item | Status |
|---|---|
| LICENSE file | ⬜ **owner decision**, release blocker |
| Release notes, changelog, install, troubleshooting, privacy, limitations | ✅ drafted |
| Screenshots from the real app | ⬜ |
| Performance baseline on target hardware (idle CPU/RAM, cold start, battery) | 🟠 latency and RTF measured (`BENCHMARKS.md`); idle/battery not |

### Technical debt

| Debt | Why it matters |
|---|---|
| Settings are Python constants in `config.py` (filler removal, spoken punctuation, language, paste keys) | Every Step 3–4 feature needs a user-editable settings store first |
| Flow and the assistant share one repo, `config.py` and `pyproject.toml` | Packaging and review cost; `config.py` mixes both |
| `.venv/bin` tools other than Pinky's have stale shebangs after the repo move | Recreate the venv when convenient |
| Untracked `assets/animation/pinky-flow-indicator.{gif,webp}` (5 MB, unused) | Delete or keep outside the repo |
| Phase docs (`PHASE14…`, `PHASE15…`) partly superseded by `RELEASE_PROGRESS.md` | Fold together at release |

## 2. Decisions needed from you

1. **Licence.** No LICENSE file; nothing can be released without one.
2. **Dictation history.** It changes the privacy promise. Proposed: opt-in, off by default, local only, retention limit, one-click clear, never in logs.
3. **Ollama (Step 7).** `ROADMAP.md` records Phase 9 (smart dictation via Ollama) as *rejected* on 2026-11-28 under principle #1 ("no network, no Ollama, no API key"). Step 7 asks to investigate it as optional. If you want that, it should be a separate opt-in component that Flow never needs, talking only to `localhost`, off by default, and `ROADMAP.md` should record the changed decision. Until you confirm, nothing is built.

## 3. Milestones (in order)

Each milestone is a set of small phases; each phase ends with tests, evidence, commits and a stop for review.

### M0 — v1.0 stabilization (this phase)

Done here: uninstall script + sandbox install/uninstall test; real service crash recovery checked; indicator validated in a real headless shell (states, themes, 200 %, fullscreen, crash, enable/disable).

**Needs you** (cannot be done from here):
- Log out/in, enable the indicator, run the checklist in `RELEASE_CHECKLIST.md` §4.
- `pinky-flow setup-insert` dialog + the app matrix in `TEXT_INSERTION_COMPATIBILITY.md`.
- `tests/manual/test_portal_hotkey.py` (decides `HOTKEY_ENABLE_PORTAL`).
- Click through the first-run window on a fresh account.
- Snap build (`sudo` for snapcraft + LXD), install `--dangerous`, run checklist §3.
- Choose a licence.

### M1 — Settings foundation (next)

One user settings file (`~/.config/pinky/settings.json`, validated, with defaults = today's constants) read by the service, plus a Preferences page for what already exists but is hidden: microphone picker, filler removal, spoken punctuation, language. No new behaviour, only exposing tested code. Unblocks M2–M4.

### M2 — Desktop experience

In order of value per effort: indicator settings page with a live preview (reuses the indicator artwork); personal dictionary editor (vocabulary + replacements); home dashboard (state, last result, quick mode switch); opt-in history (after decision 2); voice snippets (trigger phrase → stored text, delivered like dictation); local statistics (counts and latency only, no text).

### M3 — Intelligent dictation

Configurable formatting presets; application profiles (per focused app: mode, formatting, snippets); vocabulary learning from your corrections in history (suggestions you approve, never silent); multilingual with a measured language picker; live preview (needs a streaming design — measure CPU cost first). Original transcript always kept beside the formatted one so any change can be undone.

### M4 — Developer mode

Spoken symbols ("open paren", "arrow"), identifier casing (camel/snake), Markdown structure, commit-message drafting template. Nothing executed from speech; any future command that could change the system goes through a GTK confirmation dialog first (the current fail-closed stub forbids adding one without it).

### M5 — Performance engineering

Idle CPU/RAM and cold start of the service; battery drain per dictated minute (`upower` on battery); model load times. Intel Arc GPU (fix or document the OpenVINO GPU failure) and Lunar Lake NPU (needs the NPU userspace driver installed first). No acceleration claim without numbers in `BENCHMARKS.md`.

### M6 — Optional local intelligence

Only after decision 3.

## 4. Non-negotiables (checked every phase)

Offline-first; no mandatory network, API or account; no telemetry; local storage; no regression in dictation; no orphaned GNOME Shell actors (the headless shell tests guard this); near-zero idle cost; accessible UI; automated tests for each feature.
