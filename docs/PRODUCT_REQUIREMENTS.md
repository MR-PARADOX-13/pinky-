# Pinky Flow — product requirements

Version 0.1, 2026-12-03. Owner decisions still open are marked **[DECISION]**.

## Vision

The most polished private voice-typing app for Linux: press a key, speak, and
clean text appears where you were typing — without an account, a subscription,
or anything leaving the computer.

Experience benchmark: Wispr Flow. Engineering benchmarks: Handy, Vocalinux,
OpenWhispr, Voxtype ([COMPETITOR_ANALYSIS.md](COMPETITOR_ANALYSIS.md)).

## Users

| Persona | Needs |
|---|---|
| Writer / knowledge worker on Ubuntu GNOME | Fast email, chat and document dictation; clean text without fillers; works in every app |
| Developer | Dictate prompts, commit messages, Markdown and identifiers; safe in terminals; never runs anything |
| Privacy-sensitive user | Verifiable offline operation, no telemetry, control over what is stored |
| Accessibility user (RSI, motor impairment) | Reliable hands-free use, clear status, keyboard-free control, low fatigue |

## Principles (non-negotiable)

P1 Offline-first: no network after model download; no account, subscription or mandatory API.
P2 No telemetry, hidden or otherwise. Logs never contain dictated text.
P3 No silent meaning changes: every edit is explainable; the original is recoverable.
P4 Idle cost near zero: no polling, no animation, no model work while idle.
P5 Respect desktop permissions: portals and user-approved shortcuts; no `input` group, no root at runtime.
P6 No regressions: automated tests plus real-desktop checks for every release.
P7 Native, accessible, consistent: GTK 4 / libadwaita, keyboard navigable, screen-reader labels, follows the system theme.

## Requirements

Priority: **P0** v1.0 release · **P1** v1.1 · **P2** later. Status is today's.

### Core dictation (DIC)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| DIC-1 | Toggle dictation with a global shortcut | P0 | ✅ | Shortcut starts/stops in any app |
| DIC-2 | Push-to-talk (hold to dictate) | P1 | ⬜ | Recording lasts exactly while the key is held; on GNOME needs the GlobalShortcuts portal (activated/deactivated) — blocked on the portal test |
| DIC-3 | Auto-stop on silence without losing speech | P0 | ✅ code, 🟡 voice | Pauses < setting never cut speech (`tests/manual/test_endpointing.py`) |
| DIC-4 | Model choice with verified downloads and import | P0 | ✅ | sha256 pinned; interrupted download recovers |
| DIC-5 | Languages beyond English with a picker | P1 | 🟠 | Picker lists only languages whose accuracy was measured |
| DIC-6 | Live preview while speaking | P2 | ⬜ | Partial text shown in the indicator/window within 1 s; CPU cost measured first |

### Delivery (DEL)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| DEL-1 | Paste into the focused app on Wayland via the portal | P0 | 🟡 | Every app in `TEXT_INSERTION_COMPATIBILITY.md` passes or is documented |
| DEL-2 | Clipboard fallback that says why | P0 | ✅ | |
| DEL-3 | Restore the previous clipboard | P0 | ✅ | |
| DEL-4 | Skip password fields | P0 | 🟡 | GTK/Qt fields skipped; Chromium documented |
| DEL-5 | Accurate delivery feedback | P0 | ✅ | Success shown only after `Delivered` |
| DEL-6 | "Paste original instead" for the last dictation | P1 | ✅ clipboard (default) · 🟡 in-place, experimental, unverified on desktop | One action replaces the formatted text with the raw transcript |

### Text intelligence (TXT) — see [INTELLIGENCE_ENGINE.md](INTELLIGENCE_ENGINE.md)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| TXT-1 | Modes `raw`, `light`, `smart`; `light` = today's output | P1 | ✅ Preferences | Existing formatter tests pass unchanged in `light` |
| TXT-2 | Punctuation and capitalisation | P0 | ✅ | |
| TXT-3 | Filler removal (switch) | P1 | ✅ | Switch in Preferences; "like" as a verb never removed |
| TXT-4 | Spoken punctuation (switch) | P1 | ✅ (literal uses kept in smart mode) | Literal uses ("a comma-separated list") preserved |
| TXT-5 | Self-corrections (Backtrack) | P1 | ✅ smart, English | "at 2 actually 3" → "at 3"; "I actually like it" unchanged |
| TXT-6 | False-start removal | P1 | ✅ smart, exact repeats only | Restarted phrases collapsed; deliberate repetition of numbers kept |
| TXT-7 | Lists and paragraphs | P1 | ✅ smart, spoken markers only | Spoken enumerations become lists |
| TXT-8 | Personal dictionary: edit in app; suggestions learned from corrections, applied only after approval | P1 | 🟠 file only | |
| TXT-9 | Snippets (voice trigger → stored text) | P1 | ⬜ | Exact trigger only; expansion protected from later stages |
| TXT-10 | Writing styles per profile | P2 | ⬜ | Style never rewords; only casing, punctuation, contractions table |
| TXT-11 | Optional local LLM cleanup | P2 | ⬜ | Off by default, localhost only, guarded, passes the evaluation gate |
| TXT-12 | Meaning guard: numbers, negations, names, URLs, terms preserved | P1 | ✅ guard + rollback per stage | Guard violations = 0 on the evaluation corpus |

### App experience (APP)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| APP-1 | First-run setup | P0 | 🟡 | A new user reaches a successful test dictation without a terminal |
| APP-2 | Settings store + Preferences for every option | P1 | 🟠 store + formatting/privacy done | No setting requires editing `config.py` |
| APP-3 | Microphone picker with level meter | P1 | 🟠 env var only | |
| APP-4 | Indicator preferences with live preview | P1 | 🟠 JSON file | Changes apply without logging out |
| APP-5 | Home dashboard (status, last result, mode, quick actions) | P1 | 🟠 main window | |
| APP-6 | History: opt-in, retention, search, copy, delete, clear all | P1 | ⬜ **[DECISION]** | Off by default; nothing written while off |
| APP-7 | Dictionary and snippet editors | P1 | ⬜ | |
| APP-8 | Per-app profiles | P2 | ⬜ | Profile chosen by focused app id (AT-SPI), visible in the indicator bubble |
| APP-9 | Local statistics (words, time saved, latency) — no text | P2 | ⬜ | Stored locally; reset button |
| APP-10 | Privacy page (what is stored, where, delete buttons) | P1 | 🟠 `PRIVACY.md` only | |

### Developer mode (DEV)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| DEV-1 | Spoken symbols and identifier casing | P2 | ⬜ | "snake case user id" → `user_id`, protected |
| DEV-2 | Markdown structure (headings, lists, code fences) | P2 | ⬜ | |
| DEV-3 | Commit message drafting (subject + body shape) | P2 | ⬜ | Deterministic template; no Git command is run |
| DEV-4 | Terminal safety | P0 | ✅ | Paste only (Shift+Insert), never per-key typing; nothing executed |
| DEV-5 | Any future system command needs a GTK confirmation dialog | P0 | ✅ fail-closed | A test forbids such commands until the dialog exists |

### Platform and packaging (PKG)

| ID | Requirement | Pri | Status | Acceptance |
|---|---|---|---|---|
| PKG-1 | Licence file | P0 | ⬜ **[DECISION]** | |
| PKG-2 | Snap (strict) built and tested | P0 | 🟡 yaml only | Release checklist §3 passes |
| PKG-3 | Install and uninstall from source | P0 | ✅ | Sandbox round-trip test |
| PKG-4 | Service recovers from crashes | P0 | ✅ | SIGKILL → back on D-Bus in ~2 s (measured) |
| PKG-5 | GNOME Shell indicator validated on a real session | P0 | 🟡 | Checklist §4 on the real desktop |
| PKG-6 | GNOME X11, KDE Plasma, XFCE | P1 | ⬜ | Compatibility matrix filled |
| PKG-7 | .deb / AppImage / Flatpak | P2 | ⬜ | |

### Performance (PERF) — targets in [PERFORMANCE_TARGETS.md](PERFORMANCE_TARGETS.md)

## Decisions (proposed 2026-12-03 in the Stage 3A brief)

1. **Licence** (PKG-1): MIT, pending your confirmation that you may license the indicator artwork (see [LICENSE_REVIEW.md](LICENSE_REVIEW.md)). No LICENSE file added yet.
2. **History** (APP-6): opt-in, off by default, 30-day retention when enabled. Not built; nothing is written today.
3. **Push-to-talk** (DIC-2): the desktop GlobalShortcuts portal only; no elevated keyboard access.
4. **Local LLM**: off by default, local only. Not built.
5. **Default formatting mode**: light.

## Out of scope

Cloud transcription; accounts or sync; meeting recording and speaker
identification; executing arbitrary spoken commands; Windows and macOS.
