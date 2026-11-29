# Implementation Roadmap

## Decisions (2026-11-27)

1. **English first.** v1 ships English. The default model is chosen from English benchmarks (`base`/`base.en`/`small.en` candidates). Telugu and other languages come in v1.x via the model manager.
2. **GNOME first.** v1 targets GNOME (Wayland + X11). KDE and others come after v1. Phase 14 shrinks to GNOME Wayland/X11 on 24.04 + 26.04.
3. **No Store registration yet.** Build and validate on the developer machine first. Phase 13 produces a locally installable snap (`--dangerous`). Registering `pinky-ai` and Store submission wait for an explicit go.
4. **NPU:** manual driver instructions are in HARDWARE_COMPATIBILITY.md §6. Pinky never installs drivers.

Each phase ends with:
- Tests run, with their real output.
- A regression check of the existing agent (`tests/test_core.py`, `test_imports.py`, manual `main.py` run).
- Docs updated.
- A list of files changed.
- Measured numbers where relevant.
- Open issues.
- **A stop for approval.**

"Exit" lists what must be true to close a phase.

| Phase | Scope | Exit criteria |
|-------|-------|---------------|
| **0** | Audit | 5 docs delivered ✅ |
| **1** | Technical design sign-off. Also a prerequisite fix pass: missing `config.py` constants, `tools/linux.py` shell injection, `requirements.txt` → `pyproject.toml` with pinned versions, pytest setup, move manual hardware scripts to `tests/manual/`. | ✅ Done 2026-11-27: 6/6 pytest pass. Agent starts (Whisper + Kokoro GPU load). |
| **2** | `flow/audio/capture.py`: device list, select, start/stop/cancel, max-duration watchdog, disconnect handling. `voice/listener.py` delegates to it. | ✅ Done 2026-11-27: 13 mocked tests. Real mic: opens in 23–29 ms, 3 s captured on 3 devices, PipeWire stream released after stop, watchdog verified. **Pending: USB/BT unplug test** (`tests/manual/test_capture.py`). |
| **3** | VAD via `faster_whisper.vad` (no torch): speech start/end, trailing pad, auto-stop timeout. | ✅ Done 2026-11-27: 14 tests on a Kokoro-generated English fixture (`tests/fixtures/speech_en.wav`) + silence/noise. Streaming probabilities identical to faster-whisper's batch VAD. VAD cost 35 ms per 10 s of audio. Auto-stop fires timeout + 0.2–0.3 s after the last word. Real room noise → `no_speech`. **Pending: your-voice test** (`tests/manual/test_endpointing.py`). |
| **4** | STT backend protocol + faster-whisper backend. Language setting (en / te / auto). **Benchmark tiny/base/small/large-v3-turbo** on the fixed clip set. | `docs/BENCHMARKS.md` with RTF, RAM, WER/CER for English and Telugu. Default model chosen from data. |
| **5** | `text/basic.py` deterministic formatter with frozen spans. | ✅ Done 2026-11-28: whitespace normalisation, sentence-initial capitalisation, terminal punctuation, repeat-word collapse (alphabetic only - digit sequences and frozen spans excluded), optional filler removal / spoken-punctuation commands (both off by default - config.py `ENABLE_FILLER_REMOVAL`/`ENABLE_SPOKEN_PUNCTUATION`). Frozen spans: URL, path, backtick code, `--flag`, camelCase, snake_case, `file.ext`. Wired into `FlowController._transcribe()` after replacements/fuzzy-correct. 24 new table-driven tests incl. URLs, code, digit repeats, Telugu script untouched. 218/218 total pass. |
| **6** | Insertion. **Spike first**: portal RemoteDesktop + Clipboard on GNOME 50 Wayland, KDE, X11. Then implement the ordered fallback chain. | 🟡 Started 2026-11-29: `insert` mode + `CompositeInserter` fallback chain implemented (portal spike conservative; clipboard floor always available). Pending: manual matrix (Firefox, Chrome, VS Code, GNOME Terminal, gedit/Text Editor, LibreOffice, Telegram/Discord) with go/no-go per cell. |
| **7** | Hotkeys: portal GlobalShortcuts + `pinky-flow toggle` D-Bus CLI fallback. Service process. | ✅ Implemented in codebase (portal + CLI fallback + status reporting). Pending: GNOME + KDE manual verification and conflict dialog confirmation. |
| **8** | GTK4/Libadwaita UI: main window, preferences, privacy, floating indicator. | ✅ Done 2026-11-28: floating indicator already shipped as the GNOME Shell extension (`gnome-extension/`). Added `flow/ui/` (`pinky-flow-ui`): main window (live state, start/stop, output-mode switch, copy button) + preferences (hotkey status, vocabulary/replacements file links) + privacy page, all thin D-Bus clients over the existing service. 193/193 tests pass (1 new). Manual screenshots taken against the real running `pinky-flow-service`, off-screen via Xvfb. Keyboard-navigable and screen-reader-labelled for free from Adw.ActionRow/SwitchRow/StatusPage/Gtk.Button (no extra a11y plumbing needed). **Found and fixed in passing**: `flow/cli.py`'s `watch()` command was dead on arrival from a cold process (`add_signal_receiver(interface=...)` - wrong kwarg name, rejected by dbus-python; and `DBusGMainLoop(set_as_default=True)` was called after the shared SessionBus connection already existed, too late to attach). Moved the mainloop setup into `FlowClient.__init__`, before the connection opens. |
| **9** | ~~Smart Dictation via existing `OllamaModel` + diff guard + fallback.~~ | ❌ Rejected 2026-11-28: no Ollama, no external API key, anywhere in Flow (see `ROADMAP.md`'s "Not planned"). Mode 1 (Basic, Phase 5) is the only output mode. |
| **10** | Command mode: separate trigger, `SkillManager` registrations, UI permission confirm. **No orchestrator fallback** (user decision alongside Phase 9's rejection — no Ollama/API key anywhere in Flow; see `ROADMAP.md`). | ✅ Done 2026-11-28: trigger is a spoken prefix ("pinky command …", `flow/commands.py::split_command`), not a second hotkey — needs no new hotkey/portal plumbing. Matching is deterministic (skill name as phrase, case-insensitive substring, `match_skill()`) against Flow's own `SkillManager` registry (`build_default_skills()`: mode switches only — nothing that touches the filesystem/shell). `core/permissions.py`'s `PermissionManager` got the "pluggable confirm callback" the architecture called for (`confirm_callback` param, defaults to the existing `input()` behavior so `tools/linux.py`'s usage is unchanged); `flow/service.py` wires a fail-closed stub (denies — no confirmation UI exists yet) pending a real dialog in `flow/ui/`. **Safety test passes the way the exit criterion asks**: an unmatched phrase (e.g. "pinky command delete all files") falls through to the *exact same code path* as normal dictation — delivered as plain text, never executed — because there's no denylist to bypass, just no match. 231/231 tests pass (10 new). Regression: real `pinky-flow.service` restarts clean; existing agent's `tools/linux.py` behavior (via `core/permissions.py`) unchanged and covered by new tests. |
| **11** | OpenVINO STT backend (CPU/GPU, NPU if driver present) + fallback chain. | Benchmarks vs faster-whisper. Accelerator is the default only if measurably better. |
| **12** | Model manager: catalog with sizes, languages, licence, sha256, progress, resume, delete, switch. First-run model choice. | ✅ Partial 2026-11-29: catalog/delete/switch/active persistence + HTTP sha256/progress/resume verification tests added (`flow/models/manager.py`, `tests/test_model_manager.py`, CLI `models` commands). Still pending: first-run model choice UI/wizard and real HF progress UX polish. |
| **13** | Snap: `snap/snapcraft.yaml`, strict, launcher, icon, first-run. Check `pinky-ai` name availability. | 🟡 Started 2026-11-29: initial `snap/snapcraft.yaml` added (core24, strict, apps/plugs). Pending: `snapcraft` build, `--dangerous` install, confinement checks, `snap connections` doc, `pinky-ai` name check. |
| **14** | Cross-desktop testing: GNOME (Wayland/X11), KDE Plasma, XFCE (X11), Ubuntu 24.04 + 26.04 VMs. | 🟡 Started 2026-11-29: matrix template added at `docs/release/PHASE14_COMPATIBILITY_MATRIX.md`; real VM/manual runs pending. |
| **15** | Performance and release: idle CPU/RAM, startup latency, store listing, privacy policy text. | 🟡 Started 2026-11-29: baseline/checklist doc added at `docs/release/PHASE15_RELEASE_BASELINE.md`; measurements/store assets pending. |

## Risks (ranked)

1. **Text insertion on Wayland under strict snap.** It depends on portal RemoteDesktop/Clipboard behaviour per desktop. Mitigation: the Phase 6 spike before UI work, plus the clipboard-and-notify floor.
2. **Telugu accuracy** (deferred to v1.x) on small Whisper models may be poor. Mitigation: measure before enabling, offer a larger model, and evaluate Indic-specific models (licence permitting) as optional.
3. **The `audio-record` snap interface isn't auto-connected.** Mitigation: the first-run screen detects it and shows `snap connect pinky-ai:audio-record`, and an auto-connect request goes to store review.
4. **NPU under confinement** may be unreachable. Mitigation: GPU/CPU path, and NPU documented as optional.
5. **Python 3.12 (core24) vs host 3.14.** Mitigation: develop and test against 3.12 in CI as well.
