# Pinky Flow v1.0 — release progress

Persistent tracker for the v1.0 push (started 2026-12-03, branch `pinky-flow`).
✅ = done and verified as stated · 🟡 = built, needs a person or hardware to confirm · ⬜ = not done · ❌ = deliberately not doing in v1.0

**Overall: not release-ready yet.** The code-side work is done. What's left needs a person at the desktop (dialogs, real apps, real speech) or root (snapcraft/LXD). See "Your next steps".

## Audit findings (2026-12-03)

Real defects found while reading the code against the roadmap. All are fixed and have regression tests unless marked otherwise.

| # | Finding | Severity | Status |
|---|---|---|---|
| 1 | Importing `openvino` started Intel's GA4 telemetry, which forked a process to POST usage events (`~/intel/stats` counted 211 uses). It was also the source of the "1 warning" in pytest | Privacy, critical | ✅ `2d1d4f4` |
| 2 | `PortalInserter.insert()` always returned False, so "insert" mode was really clipboard mode | Release blocker | ✅ `10d5931` (portal paste implemented) |
| 3 | Every transcript was printed to stderr verbatim, and the systemd journal kept it | Privacy | ✅ `10d5931` |
| 4 | The GlobalShortcuts `preferred_trigger` was sent as `<Super><Alt>d` (GTK syntax). The spec format is `ALT+LOGO+d`. This is the likely cause of GNOME binding Ctrl+D | Hotkeys | 🟡 `3d3db88` fixed; needs `tests/manual/test_portal_hotkey.py` |
| 5 | `openvino_whisper.py` imported OpenVINO at module level, so Flow couldn't start without the optional engine | Packaging | ✅ `1032ffb` |
| 6 | The service silently downloaded `base.en` from Hugging Face on the first dictation when no model was chosen | Privacy | ✅ `1032ffb` |
| 7 | A model-load failure left the state at PROCESSING forever, and every later hotkey press was ignored | Reliability | ✅ `1032ffb` |
| 8 | Flow's install pulled the assistant's dependencies (OpenCV, Ollama, ddgs…): 835 MB vs 392 MB | Packaging | ✅ `1032ffb` |
| 9 | snapcraft.yaml ran the service as a **system** daemon (no session bus, no mic), had no D-Bus slot for `io.github.pinky.Flow`, and shipped no clipboard tools or assets | Packaging | ✅ rewritten in `1032ffb`; ⬜ not built |
| 10 | A 1 s pause closed the mic while the UI still said "Listening". Later speech was lost, and disconnect/time-limit stops were never reported | Dictation, critical | ✅ `6268ac0` |
| 11 | The main window never subscribed to the service's `Error` signal, so failures were invisible in the UI | UX | ✅ `d586830` |
| 12 | Model downloads weren't pinned or hash-checked; the existing download error handling could leave a row greyed out forever | Supply chain | ✅ `d586830` |
| 13 | **Local setup**: the repo and `.venv` moved from `~/pinky-` to `~/projects/pinky-`. The systemd unit, the `.desktop` file and every `.venv/bin/*` script still pointed at the old path; the service had crash-looped ~1,590 times | Your machine | ✅ re-ran `install-*.sh` and regenerated Pinky's entry points. Other `.venv/bin` tools (httpx, ct2 converters) still have stale shebangs: recreate the venv when convenient |
| 14 | There is no LICENSE file | Release blocker | ⬜ owner decision |

## Phases

| Phase | State | Evidence / what's left |
|---|---|---|
| A. Audit | ✅ | Table above |
| B. Audio + VAD | ✅ code · 🟡 hardware | Auto-stop/disconnect wiring + tests (`tests/test_capture.py`, `tests/test_controller.py`). Still manual: USB/Bluetooth unplug mid-recording (`tests/manual/test_capture.py`), your-voice endpointing (`tests/manual/test_endpointing.py`) |
| C. Text insertion | ✅ code · 🟡 apps | Portal CreateSession/SelectDevices verified on the real portal. `Start` + key events + every app in `docs/TEXT_INSERTION_COMPATIBILITY.md` need you |
| D. Hotkeys | ✅ GNOME custom shortcut · 🟡 portal | `pinky-flow setup-hotkey` with conflict detection, verified live (idempotent; conflicts found for `<Super>l`, `<Control><Alt>t`). The portal stays off until the manual test passes |
| E. First run + models | ✅ code · 🟡 interactive | Dialog rendered in Xvfb (Finish disabled without a model). A real download of tiny.en into a clean home: pinned sha256 matched, and an interrupted download was detected as incomplete and completed on retry. Byte-level resume is **not** demonstrated (the interrupt hit at 2.5 MB). Not yet clicked through by a person |
| F. Engines | ✅ no change needed | faster-whisper CPU is the default; OpenVINO stays optional (its GPU path is still broken on Arc 140V per `docs/BENCHMARKS.md`). No GPU/NPU acceleration is claimed |
| G. Spoken commands | ✅ | Only two harmless allowlisted mode switches exist; nothing else is executed. The confirmation stub stays fail-closed, and a test forbids adding a command that needs confirmation until a real dialog exists. GTK confirmation dialog deferred |
| H. Snap | 🟡 yaml only | Not built: `snapcraft` and LXD aren't installed and sudo needs your password |
| I. Cross-desktop | ⬜ | Only GNOME 50 Wayland on Ubuntu 26.04 is available here. Matrix: `docs/release/PHASE14_COMPATIBILITY_MATRIX.md` |
| J. Performance | see `docs/BENCHMARKS.md` | Measured on this laptop; the snap package size is unknown until it's built |
| K. Tests | ✅ | Count in the last commit message; the pytest warning is fixed (it was #1) |
| L. Docs | ✅ drafted | README, INSTALL, QUICKSTART, TROUBLESHOOTING, PRIVACY, LICENSING, KNOWN_LIMITATIONS, CHANGELOG, release notes, checklist, store listing, templates. Screenshots not taken |

## Deferred (not v1.0)

- GTK confirmation dialog for spoken commands (no command needs it)
- whisper.cpp + Vulkan engine, Intel NPU engine (`ROADMAP.md`)
- Smart dictation via Ollama (rejected: no network in Flow)
- KDE / XFCE support beyond the clipboard fallback
- Microphone choice inside the snap (`PINKY_INPUT_DEVICE` env var only)
- The GNOME Shell indicator inside the snap (a snap can't install shell extensions; ship it separately via extensions.gnome.org)

## Your next steps (exact commands)

```bash
cd ~/projects/pinky-

# 1. Automatic typing: approve the dialog once, then test in each app
.venv/bin/pinky-flow setup-insert
.venv/bin/pinky-flow setup-insert --test      # focus a text field within 5 s
#    record results in docs/TEXT_INSERTION_COMPATIBILITY.md

# 2. Does the portal now offer Super+Alt+D instead of Ctrl+D?
.venv/bin/python tests/manual/test_portal_hotkey.py
#    PASS -> set HOTKEY_ENABLE_PORTAL = True in config.py

# 3. First-run window, as a new user would see it
rm ~/.config/pinky/first-run-done 2>/dev/null; .venv/bin/pinky-flow-ui

# 4. Hardware checks
.venv/bin/python tests/manual/test_capture.py      # unplug USB/BT mic mid-recording
.venv/bin/python tests/manual/test_endpointing.py  # your voice; pauses must not cut you off

# 5. Snap build (needs root)
sudo snap install snapcraft --classic && sudo snap install lxd && sudo lxd init --auto
sudo usermod -aG lxd "$USER"   # then log out and in
snapcraft pack                 # produces pinky-ai_1.0.0_amd64.snap
sudo snap install --dangerous ./pinky-ai_1.0.0_amd64.snap
snap connections pinky-ai
```

## Log

- 2026-12-03: audit; fixes #1–#13; insertion, hotkey setup, first run, pinned models, snap yaml, docs.
- 2026-12-03: indicator rewrite and white-box fix (headless GNOME Shell tests); `scripts/flow/uninstall.sh` with a sandbox install/uninstall test; real service crash recovery checked (SIGKILL → back on D-Bus in ~2 s). Product audit and milestones: [`PRODUCT_ROADMAP.md`](PRODUCT_ROADMAP.md).
