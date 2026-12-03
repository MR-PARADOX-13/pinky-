# Pinky Flow 1.0 release checklist

Tick each item only after you have done it yourself. Write the date and a short note (or a link to the evidence) next to it. Do not release with an unticked item unless you also move it into `docs/KNOWN_LIMITATIONS.md` and the release notes.

## 1. Legal

- [ ] Licence chosen and `LICENSE` added at the repository root ([../LICENSING.md](../LICENSING.md)).
- [ ] `license: <SPDX id>` set in `snap/snapcraft.yaml`; `license` set in `pyproject.toml`.
- [ ] Each model's Hugging Face licence card checked; `flow/models/manager.py` licence fields match.
- [ ] PyAV's bundled FFmpeg licence checked.
- [ ] Full dependency licence list generated from the built snap and reviewed.
- [ ] Rights to icons and animations in `assets/` confirmed.

## 2. Code and tests

- [ ] `.venv/bin/python -m pytest` passes on the release commit. Record the count: ____
- [ ] Version set: `snap/snapcraft.yaml` `version: '1.0.0'`; decide what `pyproject.toml` `version` should say (currently `3.0.0` for the whole repo).
- [ ] `CHANGELOG.md` date filled in; "Unreleased" removed.

## 3. Snap build and install

- [ ] `snapcraft` builds `pinky-ai_1.0.0_amd64.snap` without errors.
- [ ] `sudo snap install --dangerous ./pinky-ai_1.0.0_amd64.snap` works on a clean Ubuntu 24.04 LTS install.
- [ ] Same on Ubuntu 26.04 (reference machine).
- [ ] `sudo snap connect pinky-ai:audio-record` and `pinky-ai:gsettings` work; decide which interfaces need auto-connect requests.
- [ ] The user service starts at login: `systemctl --user status snap.pinky-ai.pinky-flow-service`.
- [ ] `pinky-ai.pinky-flow models download base.en` works (network plug); the service has no network access.
- [ ] Dictation works end to end in clipboard mode inside the snap.
- [ ] `pinky-ai.pinky-flow setup-hotkey` writes the GNOME shortcut, and the shortcut toggles the snapped service.
- [ ] `pinky-ai.pinky-flow setup-insert` shows the portal dialog; insert mode works inside the snap on Wayland.
- [ ] Settings and models are written inside `~/snap/pinky-ai/`, nowhere else.
- [ ] `sudo snap remove pinky-ai` leaves nothing running; the GNOME shortcut is documented as manual cleanup.
- [ ] Decide on store aliases (`pinky-flow` instead of `pinky-ai.pinky-flow`).
- [ ] Decide how snap users get the GNOME Shell indicator (it is not in the snap).

## 4. Manual compatibility matrices

- [ ] [`docs/TEXT_INSERTION_COMPATIBILITY.md`](../TEXT_INSERTION_COMPATIBILITY.md) completed for every listed app.
- [ ] [`PHASE14_COMPATIBILITY_MATRIX.md`](PHASE14_COMPATIBILITY_MATRIX.md): GNOME Wayland row fully PASS or explained.
- [ ] Same matrix: GNOME X11, KDE Plasma Wayland, XFCE X11 rows filled in (or marked "not supported in 1.0" in the docs).
- [ ] First-run setup window tested on a fresh user account: model recommendation, download with progress, local folder import, microphone check, shortcut, automatic typing setup, test dictation.
- [ ] Password-field guard checked in GTK, Firefox, and a Chromium/Electron app (with and without accessibility on).
- [ ] Recording indicator checked on the real GNOME desktop after a log out/in (headless shell tests pass, but are not the real session): no box while idle, after opening the overview, or with the service stopped; listening waves follow your voice; "Typed into the app" only when text was actually typed, "Copied" on clipboard fallback; review bubble Copy button works; light and dark style; a fullscreen video; a display at 200% scale; `systemctl --user kill -s KILL pinky-flow` mid-dictation shows "Pinky Flow stopped" then disappears; `gnome-extensions disable`/`enable` leaves nothing behind; rapid Super+Alt+D presses end in the right state.
- [ ] Preferences → Formatting on the real desktop: mode and switches save, the preview updates, Restore defaults works, light and dark style, keyboard navigation and screen reader labels (Orca) for the preview fields.
- [ ] Smart mode by voice: say "meet at 2 actually 3", "first, eggs, second, bread", "Monday. Scratch that. Tuesday." and check the delivered text; change a setting while the service runs and confirm the next dictation uses it.
- [ ] Paste original: default copies the original; with `paste_original_in_place` on, try a GTK 4 app (gnome-text-editor), Firefox, and a Chromium/Electron app (accessibility on and off) — record "replaced", "clipboard" or "partial", and confirm no other text in the field was changed.

## 5. Hotkey

- [ ] `tests/manual/test_portal_hotkey.py` run: the GlobalShortcuts dialog offers Super+Alt+D (not Ctrl+D). If yes, decide whether to turn `HOTKEY_ENABLE_PORTAL` on; if no, leave it off and keep the gsettings shortcut.
- [ ] `pinky-flow setup-hotkey` conflict detection checked with a key GNOME already uses.

## 6. Performance

- [ ] Benchmarks recorded in [`docs/BENCHMARKS.md`](../BENCHMARKS.md) for tiny.en, base.en, distil-small.en, small.en, large-v3-turbo.
- [ ] Measurements from [`PHASE15_RELEASE_BASELINE.md`](PHASE15_RELEASE_BASELINE.md) taken: idle CPU/RAM, cold start, model load, end-to-end latency, peak memory.
- [ ] README hardware requirements updated from those numbers.

## 7. Privacy

- [ ] Confirmed by watching network traffic that dictation makes no connections after a model is downloaded.
- [ ] Confirmed the journal contains no dictated text after several dictations.
- [ ] [`docs/PRIVACY.md`](../PRIVACY.md) reviewed; date and contact filled in.
- [ ] Privacy policy published at a public URL: ____

## 8. Store listing

- [ ] Screenshots captured from the real app and saved in `docs/screenshots/`: window, preferences, first-run, GNOME indicator.
- [ ] README screenshot section updated.
- [ ] Name `pinky-ai` registered (owner approval needed; see [`SNAP_STORE_LISTING.md`](SNAP_STORE_LISTING.md)).
- [ ] Listing text, categories, contact, source and issue URLs, and privacy policy URL entered.
- [ ] Uploaded to `edge`, installed from the store on a clean machine, tested.
- [ ] Promoted to `beta` / `candidate` and tested by at least one other person.

## 9. Release

- [ ] `grade: devel` changed to `grade: stable` in `snap/snapcraft.yaml`.
- [ ] Release notes ([`RELEASE_NOTES_1.0.md`](RELEASE_NOTES_1.0.md)) finalised; "DRAFT" removed.
- [ ] Release commit tagged: `git tag -a v1.0.0 -m "Pinky Flow 1.0.0"` and pushed.
- [ ] Promoted to `stable` (owner approval).
- [ ] GitHub release created with the release notes.
