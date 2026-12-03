# Snap Store listing: pinky-ai (DRAFT)

The name `pinky-ai` is not registered yet and its availability has not been checked.

## Title

Pinky Flow

## Summary (max 78 characters)

Private, offline voice dictation for Linux. No cloud, no account.

(65 characters.)

## Description

Pinky Flow turns your voice into text on your own computer.

Press a shortcut, speak, and press it again. Your words are copied to the clipboard, or typed straight into the app you are using.

Private by design:
- Speech recognition runs locally with Whisper models (faster-whisper).
- No account, no API key, no cloud, no telemetry.
- Audio stays in memory and is never saved.
- The internet is only used when you choose to download a speech model.

Features:
- One keyboard shortcut to start and stop (Super+Alt+D by default).
- Three output modes: clipboard, automatic typing, or review before you copy.
- Choose a speech model from 75 MB to 1.6 GB.
- Add your own names and words to improve recognition.
- Recording indicator and a simple settings window.

Designed for GNOME on Ubuntu. Other desktops are not tested yet.

After installing, connect the microphone:

    sudo snap connect pinky-ai:audio-record

## Categories

- Primary: Productivity
- Secondary: Utilities

TODO (owner): check the current Snap Store category list; "Accessibility" may not exist as a store category.

## Keywords

dictation, speech to text, voice typing, whisper, offline, privacy, transcription, gnome

## Links

- Website: TODO
- Source code: TODO (e.g. the public GitHub repository URL, once public)
- Issues: TODO
- Contact: TODO
- Privacy policy: TODO (publish `docs/PRIVACY.md` at a public URL first)
- Licence: TODO (no LICENSE file yet; see `docs/LICENSING.md`)

## Screenshots

Capture from the real app and save in `docs/screenshots/`, then upload:

1. `window.png`: main window
2. `preferences.png`: Preferences (models page)
3. `first-run.png`: first-run setup window
4. `indicator.png`: GNOME recording indicator while recording

Icon: `assets/icons/icon-256.png` (already referenced in `snap/snapcraft.yaml`).

## Publishing steps

> **Do not run any of these commands without the owner's approval.** Registering a name and uploading are public, and a release to `stable` reaches users.

Prerequisites: everything in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) sections 1 to 7 is ticked, and you have a Snapcraft (Ubuntu One) account.

1. Log in:

       snapcraft login

2. Register the name (once):

       snapcraft register pinky-ai

   If the name is taken, stop and ask the owner. Changing it means editing `name:` in `snap/snapcraft.yaml` and every doc that mentions `pinky-ai`.

3. Build:

       snapcraft

4. Upload to the `edge` channel:

       snapcraft upload --release=edge pinky-ai_1.0.0_amd64.snap

5. Install from the store on a clean machine and test:

       sudo snap install pinky-ai --edge

6. Fill in the listing on the store dashboard (title, summary, description, categories, links, screenshots, privacy policy URL).

7. Request auto-connections if needed (for example `audio-record`) in the Snapcraft forum's store-requests category. TODO (owner): decide.

8. Set `grade: stable` in `snap/snapcraft.yaml`, rebuild and upload. Then promote, one channel at a time, after testing each:

       snapcraft status pinky-ai
       snapcraft release pinky-ai <revision> beta
       snapcraft release pinky-ai <revision> candidate
       snapcraft release pinky-ai <revision> stable

   Use the revision number printed by `snapcraft upload` or shown by `snapcraft status`.
