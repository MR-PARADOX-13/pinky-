# Pinky Flow v1.0 — release progress

Persistent tracker for the v1.0 push (started 2026-12-03, branch `pinky-flow`).
✅ = done and verified as stated · 🟡 = built, needs a person or hardware to confirm · ⬜ = not done · ❌ = deliberately not doing in v1.0

**Overall: not release-ready.** Last verified 2026-12-07 at commit `2b3391f` plus the release-engineering changes below. 511 automated tests pass, and `scripts/release/preflight.py --network` gives 8 PASS, 0 FAIL, 1 SKIP (shellcheck isn't installed). What blocks 1.0: a licence decision, the artwork provenance question, a snap that has never been built, and manual checks that need a person at the desktop. Full report: [`release/RELEASE_READINESS.md`](release/RELEASE_READINESS.md).

How to re-verify:

- `scripts/release/preflight.py [--network]`: every check that needs no hardware or desktop.
- `scripts/release/manual_validation.py`: the interactive manual checks. Results go to `docs/release/validation/`.
- [`release/SNAP_BUILD.md`](release/SNAP_BUILD.md): reproducible amd64/arm64 snap builds.

## Release engineering findings (2026-12-07)

Each was reproduced before it was fixed. Every fix has a regression test that fails on the old code and passes on the new.

| # | Finding | Severity | Status / evidence |
|---|---|---|---|
| 15 | `pinky-flow models delete ..` called `rmtree` on `MODELS_DIR/..` (also `""`, `../x`, `/abs`). `models use` accepted the same names | Data loss | ✅ `flow/models/manager.py` `_check_name`; `tests/test_model_manager.py::test_unsafe_model_names_never_touch_the_filesystem` (6 cases fail on the old code) |
| 16 | The RemoteDesktop restore token was created with the umask (0644) and then chmod'ed to 0600 | Security, low | ✅ created 0600 with `os.open`; `tests/test_insert.py::test_saved_token_is_private_from_creation` |
| 17 | A download error containing `<` (requests' `ConnectTimeout` repr) rendered as an **empty** toast: libadwaita parses toast titles as markup | UX | ✅ reproduced in Xvfb (GTK warning, blank label); `use_markup=False` on toasts and dynamic subtitles; regression added to `tests/test_ui_formatting.py` |
| 18 | The user unit had no start limit. The journal shows 28,239 restarts of a missing binary between 2026-11-30 and 2026-12-03 | Reliability | ✅ `StartLimitIntervalSec=60`, `StartLimitBurst=5`; `tests/test_install_scripts.py`. Re-run `scripts/flow/install-systemd-service.sh` to apply it on this machine |
| 19 | The README and release notes didn't mention formatting modes, smart mode or Paste original | Docs | ✅ added |
| 20 | Snap builds weren't reproducible: only top-level pins, no platforms, no build procedure | Packaging | ✅ `snap/constraints.txt` (full closure), `platforms: amd64, arm64`, `tests/test_snap_config.py`, `release/SNAP_BUILD.md`. ⬜ still never built |
| 21 | **Artwork provenance.** The shipped app icon and the main-window video carry a four-point sparkle mark consistent with an AI generator's visible watermark. The icon also has paper-texture residue on dark backgrounds | Licensing / quality, **blocker until the owner decides** | ⬜ owner. Details: `LICENSE_REVIEW.md` → "Provenance findings" |
| 22 | Untracked `pinky-flow-indicator.{gif,webp}`: 180×101 renders of `animationref.mp4` (same mark), used by nothing, 5.3 MB | Hygiene | ⬜ owner: don't commit; keep or delete outside the repo. Left untouched |
| 23 | Snap risk (unverified): `sounddevice` finds PortAudio via `ldconfig -p`, which reads the host's cache inside strict confinement, so it may fail on hosts without `libportaudio2` | Packaging | 🟡 test step in `SNAP_BUILD.md` and `manual_validation.py --only snap` |
| 24 | Snap risk (unverified): the UI app has no `home` plug, so importing a model folder depends on the file-chooser portal | Packaging | 🟡 manual step `snap-import` |
| 25 | Idle wakeups: the AT-SPI focus listener (password guard) wakes the service ~20×/s. Isolated: bare GLib loop 0.1/s, + listener 21.4/s. Idle CPU is 0.3 % of a core (30 s sample), within the ≤ 0.5 % target | Performance, post-release | 🟡 documented; possible fix: listen only in insert mode |

Checked and found clean on 2026-12-07:

- No known CVEs in the Flow runtime closure (pip-audit, 33 packages).
- Every binary dependency has cp312 manylinux wheels for x86_64 and aarch64.
- The wheel built from HEAD contains only code and metadata. No `.env` is present, and no secrets are committed.
- The service journal has no dictated text (only startup and crash-loop lines; no dictations were logged in the retained window).
- No markup or exec paths in the GNOME extension.
- D-Bus methods are limited to start/stop/cancel/toggle/mode/paste-original. The command allowlist is unchanged.
- Python 3.12 syntax holds for core24.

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
| H. Snap | 🟡 recipe validated statically, never built | 2026-12-07: pinned closure, amd64+arm64 platforms, static tests, build guide `release/SNAP_BUILD.md`. Not built: snapcraft/LXD need root; two unverified risks (#23, #24) |
| I. Cross-desktop | ⬜ | Only GNOME 50 Wayland on Ubuntu 26.04 is available here. Matrix: `docs/release/PHASE14_COMPATIBILITY_MATRIX.md` |
| J. Performance | see `docs/BENCHMARKS.md` | Measured on this laptop; the snap package size is unknown until it's built |
| K. Tests | ✅ | 511 passed 2026-12-07 (`scripts/release/preflight.py`) |
| L. Docs | ✅ drafted | README, INSTALL, QUICKSTART, TROUBLESHOOTING, PRIVACY, LICENSING, KNOWN_LIMITATIONS, CHANGELOG, release notes, checklist, store listing, templates. Screenshots not taken |

## Deferred (not v1.0)

- GTK confirmation dialog for spoken commands (no command needs it)
- whisper.cpp + Vulkan engine, Intel NPU engine (`ROADMAP.md`)
- Smart dictation via Ollama (rejected: no network in Flow)
- KDE / XFCE support beyond the clipboard fallback
- Microphone choice inside the snap (`PINKY_INPUT_DEVICE` env var only)
- The GNOME Shell indicator inside the snap (a snap can't install shell extensions; ship it separately via extensions.gnome.org)

## Your next steps (exact commands)

Owner decisions first: the licence (PKG-1) and the artwork (#21, #22). Then run `.venv/bin/python scripts/release/manual_validation.py`, which walks through the steps below and records each result.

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
- 2026-12-07: release-engineering pass. Fixes #15–#18 with regression tests; preflight and manual-validation scripts; snap pins, platforms and build guide; provenance findings; readiness report.
- 2026-12-03: indicator rewrite and white-box fix (headless GNOME Shell tests); `scripts/flow/uninstall.sh` with a sandbox install/uninstall test; real service crash recovery checked (SIGKILL → back on D-Bus in ~2 s). Product audit and milestones: [`PRODUCT_ROADMAP.md`](PRODUCT_ROADMAP.md).
