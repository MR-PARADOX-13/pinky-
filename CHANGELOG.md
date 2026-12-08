# Changelog

All notable changes to Pinky Flow are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

This changelog covers Pinky Flow (dictation) only, not the Pinky chat assistant in the same repository.

## [1.0.0] - Unreleased

First release of Pinky Flow: private, offline voice dictation for GNOME on Ubuntu.

### Changed

- Light formatting no longer edits inside emails, code (`a==b`, `$HOME`, `x->y`), short flags (`-rf`) or version numbers, keeps repeated number words and negations ("one one two", "no no"), and no longer capitalises the second word when a sentence starts with a file name or other protected text.

### Added

- Offline dictation pipeline: microphone capture, voice activity detection, faster-whisper speech recognition (CPU, int8), text formatting and delivery. No network, no API key, no account.
- Background D-Bus service `pinky-flow-service` (`io.github.pinky.Flow`) with a state machine (idle, recording, processing, inserting), and a systemd user unit.
- `pinky-flow` command-line client: `start`, `stop`, `cancel`, `toggle`, `state`, `mode`, `watch`, `diagnose`, `models`, `setup-hotkey`, `setup-insert`.
- GTK 4 / libadwaita window `pinky-flow-ui` with start/stop, output mode and Preferences (shortcut status, vocabulary and replacement files, models).
- GNOME Shell extension with a floating recording indicator (GNOME Shell 50): a drawn push button (red while listening, orange while transcribing and delivering, green when the text has arrived, slate on errors) whose halo and sound waves follow your real microphone level. A short message says how the text arrived: typed into the app, copied for Ctrl+V, ready to review (with a Copy button), or command done. Settings in `~/.config/pinky/indicator.json` (position including the middle of the left/right edge, size, margin, glow, speed, sensitivity, reduced motion, and `show_fullscreen` to stay visible over fullscreen apps).
- D-Bus signals for the indicator: `Level(d)` (microphone loudness 0..1, about 15 times a second, only while recording; a number only, never audio) and `Delivered(sb)` (how each transcript was delivered and whether it worked).
- Three output modes: `clipboard` (default), `insert` (automatic paste into the focused app through the desktop's Remote Desktop portal, restoring your previous clipboard text after 1 s, skipping detected password fields, falling back to the clipboard with a notification that says why) and `review`.
- `pinky-flow setup-insert` for the one-time automatic-typing permission, with `--test` and `--revoke`.
- `pinky-flow setup-hotkey`: binds a GNOME custom shortcut (default Super+Alt+D) and refuses keys already used by GNOME or another custom shortcut.
- Model manager: catalog of tiny.en, base.en, small.en, distil-small.en and large-v3-turbo; download on request with progress and resume; verify, delete and switch models. Models are stored under `$XDG_DATA_HOME/pinky/models`.
- Custom vocabulary (`vocabulary.txt`) to bias recognition toward names and terms, a replacement map (`replacements.txt`), and fuzzy correction of new mis-hearings of vocabulary words.
- Voice command mode with a fixed allowlist of two actions: "pinky command switch to review mode" and "pinky command switch to clipboard mode". Anything else is typed as text. Nothing is ever executed from speech.
- Pinky Intelligence Engine (`flow/text/engine.py`): text formatting as separate stages in three modes, `raw`, `light` (default, same output as before) and `smart` (adds filler removal and explicit number corrections such as "at 2 actually 3" → "at 3"). A meaning guard checks every stage: numbers with units, negations, names, dictionary words, URLs, emails, paths, code and command flags may only change through a declared, validated edit. A stage that breaks this, or crashes, is undone on its own and the rest still runs. Set the mode with `TEXT_MODE` in `config.py`.
- `pinky-flow paste-original` (D-Bus `PasteOriginal`, and a button in Preferences → Privacy): copies the last dictation's unformatted transcript to the clipboard. An experimental setting replaces typed text in place, only in the same still-focused field after re-checking every step.
- Preferences → Formatting: mode (raw, light, smart), filler removal, spoken punctuation, dictionary protection, and the smart features, each with a description, a live preview that runs the real formatter, and Restore defaults. Saved in `~/.config/pinky/settings.json` (validated, atomic, schema-versioned; a broken file is set aside and defaults used) and applied on the next dictation without a restart. See `docs/CONFIGURATION.md`.
- Smart mode: corrections of weekdays, dates, months, times and names ("Monday actually Tuesday", "John I mean Mary"), "… Scratch that.", false starts ("I think we I think we should"), "new paragraph", "colon", and spoken lists ("first, … second, …", "number one …", "bullet point …") with sentence capitals. English rules are skipped for other languages.
- Pluggable speech engine registry with priority-based fallback: faster-whisper CPU (default), faster-whisper CUDA, OpenVINO CPU and GPU (optional extra).
- Read-only hardware scanner and `pinky-flow diagnose [--json]` report that contains no personal data.
- Snap packaging recipe (`pinky-ai`, core24, strict confinement).
- Documentation: install, quick start, troubleshooting, privacy policy, known limitations, licensing review, contributor guide for backends, hardware report issue template.

### Changed

- English is pinned by default instead of auto-detected. On the benchmark set this kept accuracy the same and cut latency by 39%.
- Flow installs without the chat assistant's dependencies (`pip install -e .`); the assistant moved to the `[assistant]` extra.

### Fixed

- `pinky-flow models delete ..` (or `""`, `../x`) deleted the folder above the models directory. Model names are now validated everywhere a name becomes a path; `models use` validates too.
- The automatic-typing permission token was written world-readable for a moment before `chmod 600`. It is now created private.
- A model-download error containing `<` or `&` (for example a connection timeout) showed as an empty notification in Preferences and the first-run window. Notifications and file paths are now shown as plain text.
- The systemd user unit restarted forever when its program was missing (it looped about 28,000 times on the reference machine after the repository moved). It now stops after 5 failed starts in a minute; single crashes still restart.
- The recording indicator left two blank white rounded boxes in a screen corner whenever the extension was enabled, even with the service stopped. GNOME Shell re-shows fullscreen-tracked chrome on every overview or fullscreen change, which undid the extension's "hidden" state; the indicator now hides only its own children inside shell-managed wrappers. Covered by tests that run the extension in a real headless GNOME Shell.
- The indicator never claims the text was typed before the service confirms it: success is shown only on `Delivered`, and clipboard fallback, review and commands each get their own feedback.
- If the service stops or crashes mid-dictation, the indicator says "Pinky Flow stopped" and then disappears, instead of staying stuck on "Listening".
- A matched voice command's status message was typed into the focused app as if it had been dictated.
- The D-Bus service failed to start because its main loop was attached too late.
- `pinky-flow state` called `Get()` through the wrong D-Bus interface.
- The service recovers from model load errors and reports "no speech model installed" instead of failing.
- The service no longer downloads anything; it only loads local models.
- GlobalShortcuts portal trigger was sent in GTK format instead of the portal format.

### Security and privacy

- OpenVINO's own telemetry is forced off before OpenVINO is imported.
- Dictated text is not written to logs, only character counts.
- The automatic-typing permission token is stored with mode 0600.

### Known issues

- The snap has not been built or tested.
- Automatic typing has not been checked across apps; see `docs/TEXT_INSERTION_COMPATIBILITY.md`.
- GNOME on X11, KDE and XFCE are untested.
- The GlobalShortcuts portal is disabled by default (GNOME bound Ctrl+D); the format fix is not verified yet.
- The new first-run setup window is not tested.
- Insert mode does not restore non-text clipboard content (such as images).
- GNOME shows a brief screen-sharing indicator during each automatic paste.
- Password-field detection is best-effort.
- OpenVINO GPU does not work on Intel Arc 140V.
- Only base and base.en have benchmark numbers.
- No LICENSE file yet.

See `docs/KNOWN_LIMITATIONS.md` for details.
