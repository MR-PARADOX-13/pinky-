# Pinky Flow — product roadmap and audit

Audit date: 2026-12-03, branch `pinky-flow` (commit `9b3dbe8` plus this phase).
Scope: Pinky Flow only (`flow/`, `gnome-extension/`, `scripts/flow/`, `snap/`,
`packaging/`). The Pinky chat assistant in the same repository (`core/`,
`tools/`, `voice/`, `kokoro_intel/`) is out of scope.

This builds on [`RELEASE_PROGRESS.md`](RELEASE_PROGRESS.md) (the v1.0
tracker) and [`IMPLEMENTATION_ROADMAP.md`](IMPLEMENTATION_ROADMAP.md) (the
original phases). Related: [competitor analysis](COMPETITOR_ANALYSIS.md),
[feature parity matrix](FEATURE_PARITY_MATRIX.md), [requirements](PRODUCT_REQUIREMENTS.md),
[performance targets](PERFORMANCE_TARGETS.md), [Intelligence Engine design](INTELLIGENCE_ENGINE.md).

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
| Spoken punctuation ("comma", "new line") | ✅ | Switch in Preferences → Formatting (`settings.json`), off by default (updated 2026-12-07) |
| Filler-word removal | ✅ | Switch in Preferences → Formatting; always on in smart mode (updated 2026-12-07) |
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
| Untracked `assets/animation/pinky-flow-indicator.{gif,webp}` (5 MB, unused; same sparkle mark as `animationref.mp4`, see `LICENSE_REVIEW.md`) | Owner: delete or keep outside the repo |
| Phase docs (`PHASE14…`, `PHASE15…`) partly superseded by `RELEASE_PROGRESS.md` | Fold together at release |

## 2. Decisions needed from you

1. **Licence.** Proposed MIT (2026-12-03). Dependencies checked, all compatible ([LICENSE_REVIEW.md](LICENSE_REVIEW.md)); waiting for you to confirm the indicator artwork's origin before adding the LICENSE file.
2. **Dictation history.** Proposed 2026-12-03: opt-in, off by default, 30-day retention, local only, one-click clear, never in logs. Not built.
3. ~~Ollama~~ **Decided 2026-12-03** by the product brief: an optional local model stage is allowed — off by default, `localhost` only, guarded, and shipped only if it beats the deterministic pipeline on the evaluation corpus ([INTELLIGENCE_ENGINE.md](INTELLIGENCE_ENGINE.md) §7). Recorded in `ROADMAP.md`.
4. **Push-to-talk route**: GlobalShortcuts portal (blocked on the manual portal test) — evdev is excluded because it needs the `input` group.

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

### M1 — Intelligence Engine foundation (next)

1. ✅ (2026-12-03, Stage 3A) Engine, guard, `raw`/`light`/`smart` modes, number self-corrections, "paste original" ([INTELLIGENCE_ENGINE.md](INTELLIGENCE_ENGINE.md) §13). In-place paste-original still needs a real-desktop check.
2. ✅ (Stage 3B) Settings store (`~/.config/pinky/settings.json`, [CONFIGURATION.md](CONFIGURATION.md)) and Preferences → Formatting / Privacy with a live engine preview. Still to do: microphone and language pickers, indicator settings UI.

### M2 — Smart dictation

✅ (Stage 3B) Corrections (numbers, times, weekdays, dates, names, "scratch that"), false starts, paragraphs, lists. Next: snippets, then profiles per app and styles.

### M3 — App experience

Dashboard, dictionary and snippet editors, opt-in history (after decision 2), indicator preferences with live preview (reusing the indicator artwork), privacy page, local statistics. Push-to-talk once the portal route is confirmed.

### M4 — Developer mode

Spoken symbols and identifier casing, Markdown, commit-message drafting, structured prompt templates; nothing executed from speech.

### M5 — Performance engineering

Protocol and targets in [PERFORMANCE_TARGETS.md](PERFORMANCE_TARGETS.md): idle/cold-start/energy measurements, Parakeet and whisper.cpp-Vulkan evaluation, Intel GPU fix or report, NPU after the driver is installed, and same-machine comparisons with Handy, Vocalinux and Voxtype.

### M6 — Optional local LLM stage

Behind the evaluation gate (§7 of the engine design).

## 4. Non-negotiables (checked every phase)

Offline-first; no mandatory network, API or account; no telemetry; local storage; no regression in dictation; no orphaned GNOME Shell actors (the headless shell tests guard this); near-zero idle cost; accessible UI; automated tests for each feature.
