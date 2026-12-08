# Pinky Flow 1.0: release readiness report

Date: 2026-12-07 · Branch `pinky-flow` · Base commit `2b3391f` plus the uncommitted release-engineering changes listed in §4
Machine: ThinkPad E14 Gen 7, Ubuntu 26.04, GNOME Shell 50.1 on Wayland, x86_64

## 1. Verdict: not release-ready

The automated side is green, but 1.0 cannot ship until the items in §5.1 are closed. Four of them can't be done from here: a licence decision, an artwork decision, a snap build (needs root), and the manual validation run (needs a person at the desktop). Nothing in this report was marked as passing without being run.

| Area | State |
|---|---|
| Automated tests | ✅ **511 passed**, 0 failed (`scripts/release/preflight.py`, 2026-12-07) |
| Preflight (no hardware) | ✅ 8 PASS · 0 FAIL · 1 SKIP (shellcheck not installed) |
| P0 requirements | 10 ✅ · 5 🟡 need manual/hardware validation · 2 ⬜ blocked (licence, snap build) |
| Manual validation | ⬜ not run: 42 steps in `scripts/release/manual_validation.py`, 0 recorded |
| Snap | 🟡 recipe statically validated, **never built** |
| Licence | ⬜ owner decision (PKG-1) |
| Artwork provenance | ⬜ owner decision (new finding, §6) |

## 2. How each claim was checked

| Claim | Command / method | Result |
|---|---|---|
| Test suite | `scripts/release/preflight.py` → `pytest -q` | 511 passed in 123 s |
| Code runs on the snap's Python | `ast.parse(..., feature_version=(3, 12))` over `flow/`, `config.py`, `core/` | 66 files OK |
| systemd unit | `systemd-analyze --user verify` | OK |
| Desktop entries | `desktop-file-validate packaging/*.desktop` | OK (the snap's `${SNAP}` icon path is expected to fail this tool; snapcraft rewrites it) |
| Extension syntax | `node --check` on every module | OK; behaviour is covered by the headless GNOME Shell tests in pytest |
| What the snap installs | wheel built from `git archive HEAD` | 113 files: `.py` and metadata only, no data or secrets |
| Known vulnerabilities | `pip-audit` over `snap/constraints.txt` (33 packages) | none found |
| ARM64 viability | PyPI wheel listing for every pinned binary package | cp312 manylinux wheels exist for x86_64 and aarch64 |
| Idle cost | `/proc/<pid>/stat` over 30 s on the running service | 0.3 % of one core, 116 MB RSS (target ≤ 0.5 %, ≤ 150 MB) |
| Idle wakeup source | Isolated experiment: bare GLib loop vs the same loop + `focus.start_tracking()` | 0.1 → 21.4 main-thread wakeups/s |
| No dictated text in logs | Service journal, all retained lines grouped by pattern | Only startup, shutdown and crash-loop lines. No dictations happened in the retained window, so this confirms nothing leaked, not that a dictation logs safely; `tests/test_privacy.py` covers the code path |

## 3. Requirements reconciliation (P0, from `PRODUCT_REQUIREMENTS.md`)

| ID | Requirement | Code | Automated | Manual / hardware | Status |
|---|---|---|---|---|---|
| DIC-1 | Global shortcut toggle | ✅ | ✅ | ✅ gsettings route verified live 2026-12-03; portal route 🟡 | ✅ |
| DIC-3 | Auto-stop without losing speech | ✅ | ✅ | ⬜ `mic-endpointing` | 🟡 |
| DIC-4 | Verified model downloads + import | ✅ | ✅ | ✅ real tiny.en download 2026-12-03 | ✅ |
| DEL-1 | Portal paste on Wayland | ✅ | ✅ | ⬜ app matrix (8 apps) | 🟡 |
| DEL-2/3/5 | Fallback with reason, clipboard restore, accurate feedback | ✅ | ✅ | — | ✅ |
| DEL-4 | Skip password fields | ✅ | ✅ | ⬜ GTK, Firefox, Chromium | 🟡 |
| TXT-2 | Punctuation and capitalisation | ✅ | ✅ | — | ✅ |
| DEV-4/5 | Terminal safety; no unconfirmed commands | ✅ | ✅ | — | ✅ |
| APP-1 | First run without a terminal | ✅ | ✅ Xvfb | ⬜ fresh account | 🟡 |
| PKG-1 | Licence file | — | — | — | ⬜ **owner** |
| PKG-2 | Snap built and tested | 🟡 recipe | ✅ static | ⬜ build + §3 checklist | ⬜ |
| PKG-3/4 | Install/uninstall; crash recovery | ✅ | ✅ | ✅ SIGKILL → back in ~2 s | ✅ |
| PKG-5 | Indicator on a real session | ✅ | ✅ headless shell | ⬜ log out/in checklist | 🟡 |

Corrections to the docs: the roadmap still listed filler removal and spoken punctuation as "no UI switch" (fixed). The README and release notes didn't mention formatting modes or Paste original (fixed). No P0 requirement turned out to be missing from the code.

## 4. Issues fixed in this pass

Each was reproduced first. Each regression test fails on the old code and passes on the new.

| # | Issue | Fix | Test |
|---|---|---|---|
| 15 | **Data loss:** `pinky-flow models delete ..` (or `""`, `../x`, `/abs`) ran `rmtree` outside the models folder | One name check in `_model_dir`; `set_active` validates; the CLI prints the error | `test_unsafe_model_names_never_touch_the_filesystem` (6 cases) |
| 16 | Restore token briefly world-readable | Created 0600 via `os.open` | `test_saved_token_is_private_from_creation` |
| 17 | Download errors containing `<` showed an **empty** toast (libadwaita markup) | `use_markup=False` on toasts and dynamic subtitles | Xvfb render check in `test_ui_formatting.py` |
| 18 | User unit crash-looped forever (28,239 restarts in the journal) | `StartLimitIntervalSec=60` / `StartLimitBurst=5` | `test_service_unit_gives_up_on_a_crash_loop` |
| 19 | Undocumented features | README, release notes, roadmap, `TESTING.md` | — |
| 20 | Non-reproducible snap inputs | `snap/constraints.txt`, `platforms`, `SNAP_BUILD.md` | `tests/test_snap_config.py` (6 tests) |

Files changed: `flow/models/manager.py`, `flow/cli.py`, `flow/insert/portal.py`, `flow/ui/preferences.py`, `flow/ui/firstrun.py`, `packaging/pinky-flow.service`, `snap/snapcraft.yaml`. New: `snap/constraints.txt`, `scripts/release/{preflight,manual_validation}.py`, `tests/test_snap_config.py`, `docs/release/{SNAP_BUILD,RELEASE_READINESS}.md`. Nothing was committed, pushed or tagged.

## 5. Remaining work

### 5.1 Release blockers (must close before 1.0)

| # | Blocker | Owner action | Unblocks |
|---|---|---|---|
| B1 | No LICENSE file (PKG-1) | Choose a licence. MIT was proposed and dependencies are compatible (`LICENSE_REVIEW.md`) | `pyproject`/snap `license`, store listing |
| B2 | **Artwork provenance**: the shipped icon and main-window video show a mark consistent with an AI generator's watermark; their origin is unrecorded | Confirm the source and terms, or replace the art | B1 (the licence can't cover art of unknown origin), store listing |
| B3 | Snap never built (PKG-2) | Root: snapcraft + LXD, then `SNAP_BUILD.md` on amd64 (and arm64 if shipping it) | Checklist §3, store |
| B4 | PortAudio inside the strict snap (unverified risk #23) | Test on a host **without** `libportaudio2` | Dictation in the snap at all |
| B5 | Manual validation not run | `scripts/release/manual_validation.py`: first run, mic, hotkey, indicator, insertion matrix, password fields, privacy | DIC-3, DEL-1, DEL-4, APP-1, PKG-5 |
| B6 | Version and grade | Decide `pyproject` version (3.0.0 for the whole repo) vs snap 1.0.0; `grade: stable` after the checklist | Release |
| B7 | Release checklist | 51 unticked items in `RELEASE_CHECKLIST.md`; tick or move each to `KNOWN_LIMITATIONS.md` | Tag |

Scope: 1.0 is GNOME on Wayland. Leaving X11, KDE and XFCE untested is fine as a documented limitation (`KNOWN_LIMITATIONS.md`), not a blocker. That matches the requirements (PKG-6 is P1).

### 5.2 Optional, after release

| Item | Why it can wait |
|---|---|
| AT-SPI listener only in insert mode (~20 idle wakeups/s → ~0) | Idle CPU is already within target (0.3 % ≤ 0.5 %) |
| Measure the main window's looping 720p video cost; pause it when the window is hidden | Only while the window is open |
| Ship only Flow code in the snap (assistant packages `core/`, `tools/`, `voice/`, `kokoro_intel/` are installed but unused) | No runtime effect; `flow/commands.py` and `service.py` still import `core.skill_manager`/`core.permissions`, so splitting needs care |
| Install `shellcheck` so preflight covers the shell scripts | The scripts are covered by the sandbox install/uninstall test |
| P1 features: push-to-talk, language picker, mic picker, indicator preferences, dictionary/snippet editors, opt-in history | P1 by definition (`PRODUCT_REQUIREMENTS.md`) |
| Energy per dictated minute, cold start, model-loaded idle RAM | `PERFORMANCE_TARGETS.md` lists them as not measured; not P0 |
| OpenVINO GPU on Arc 140V | CPU default works; already documented |

## 6. Indicator animations (`pinky-flow-indicator.gif` / `.webp`, untracked)

| Question | Finding |
|---|---|
| Integration | **None.** No code, test, packaging or doc uses them. The indicator uses `pinky-classic/*.png` layers; the window plays `animationref.mp4` |
| What they are | 180×101 downscaled renders of `animationref.mp4` (1280×720, 10 s). 120 frames at 80 ms, a 9.6 s loop. Same three-key content |
| Visual quality | Too small for HiDPI. The GIF is 256-colour; the WebP's alpha is unused (opaque paper background). Both include the corner sparkle mark |
| Performance | 2.1 MB + 3.2 MB for 9.6 s at 180×101, larger per pixel than the 3.5 MB 720p MP4. A GdkPixbuf GIF animation would decode on the CPU every frame |
| Licensing provenance | Undetermined. Same mark as `animationref.mp4` and `iconref.png`, no metadata. See `LICENSE_REVIEW.md` → "Provenance findings" |
| Recommendation | Don't commit them. Delete them or keep them outside the repository (owner's call; left untouched because untracked files can't be recovered with git) |

The shipped icon is a bigger concern than the GIF/WebP. `icon-256.png` (snap icon, desktop file, store) still has the mark and about 13,800 semi-transparent texture pixels that show as a grey smear on dark backgrounds.

## 7. Audit summaries

**Security.** Same-user trust boundary: any process of the same user can call the session-bus service (start recording, read `TranscriptReady`). That is normal for desktop services; the strict snap's D-Bus mediation limits it to connected snaps. Nothing is executed from speech (two allowlisted mode switches). No `shell=True`, `eval` or unsafe deserialisation in Flow. Subprocess calls use argument lists. Settings are validated and written atomically with 0600. Models come from a pinned Hugging Face revision with a sha256 of `model.bin`; `config.json` and `tokenizer.json` are protected only by the pinned revision over HTTPS (acceptable). Fixed: #15, #16.

**Privacy.** No telemetry. OpenVINO telemetry is off, and the env var is set in both `config.py` and the snap. Logs carry character counts, not text. The original transcript stays in memory only, for 2 minutes by default. The snap service has no `network` plug. Still to observe by hand: network silence during dictation (`priv-network`) and the journal after real dictations (`priv-journal`).

**Architecture.** Flow is cleanly layered (audio → STT → text engine → delivery, D-Bus service, UI and extension as clients). Debt: Flow imports two modules from the assistant's `core/`, and `config.py` and `pyproject.toml` are shared with the assistant, so the snap installs unused assistant code.

**Performance.** Measured idle 0.3 % CPU and 116 MB RSS. Recording-only timers (level meter, capture watchdog) stop when idle. STT latency and RTF are in `BENCHMARKS.md`. Not measured: energy, cold start, the video's cost.

**Dependencies.** 33 pinned runtime packages, no known CVEs, all with amd64 and arm64 wheels. Licences were reviewed earlier (`LICENSE_REVIEW.md`); the snap will also need the LGPL notices for the GTK stack.

## 8. Not verified here, and why

- Anything needing root: the snap build and install.
- Anything needing a person or hardware: dialogs, real apps, your voice, unplugging a mic, a log out/in for the indicator, Orca.
- Other desktops (not available on this machine).
- ARM64 at runtime: only wheel availability was checked; no arm64 machine is available.
