# Pinky Flow 1.0: release notes (DRAFT)

> Draft. Not released. Update the date, the install instructions and the "Tested on" section before publishing. Remove anything the release checklist did not confirm.

Release date: TODO

## What it is

Pinky Flow is voice dictation for Linux that runs entirely on your computer. Press a shortcut, speak, press it again, and the text goes to your clipboard or straight into the app you are using.

- No account, no API key, no cloud, no telemetry.
- Audio stays in memory and is never saved.
- The internet is only used when you choose to download a speech model.

## Highlights

- **One shortcut.** `pinky-flow setup-hotkey` binds Super+Alt+D and checks it does not clash with an existing GNOME shortcut.
- **Three output modes.** Clipboard (default), automatic typing into the focused app, or review in the Pinky Flow window.
- **Automatic typing with care.** Uses the desktop's own permission dialog, puts your clipboard text back afterwards, and skips password fields when the app reports them.
- **Pick your model.** Five Whisper models from 75 MB to 1.6 GB, downloaded only when you ask.
- **Better names.** Add your own vocabulary and corrections.
- **Formatting you control.** Preferences → Formatting: Raw, Light (default) or Smart, with a live preview. Smart applies spoken corrections ("at 2 actually 3" → "at 3"), removes exact false starts and turns spoken lists into lists. A meaning guard undoes any step that would change numbers, negations, names or links.
- **Paste original.** Changed your mind about the formatting? `pinky-flow paste-original` (or Preferences → Privacy) copies exactly what you said. The original is kept in memory only, for 2 minutes by default.
- **Two safe voice commands.** "pinky command switch to review mode" and "pinky command switch to clipboard mode". Nothing else is ever executed from speech.
- **Recording indicator** for GNOME Shell 50, and a GTK 4 / libadwaita window.
- **First-run setup** that recommends a model for your hardware, checks the microphone and sets up the shortcut.
- **`pinky-flow diagnose`** shows which speech engine your hardware uses and why.

## Install

Snap (TODO: after publication):

    sudo snap install pinky-ai
    sudo snap connect pinky-ai:audio-record

From source: see [docs/INSTALL.md](../INSTALL.md).

## Tested on

TODO (owner): fill in from the completed matrices. As of this draft, only the reference machine (Ubuntu 26.04, GNOME 50, Wayland, Intel Core Ultra 7 258V) has been used, and the snap has not been tested.

## Performance

On the reference machine (Intel Core Ultra 7 258V, CPU only), the base.en model transcribes a typical 8-second clip in about 0.8 s, using about 490 MB of RAM. Other models: TODO, see [docs/BENCHMARKS.md](../BENCHMARKS.md).

## Known issues

- Automatic typing replaces images or files on the clipboard without restoring them.
- GNOME briefly shows a screen-sharing indicator during each automatic paste.
- Password-field detection is best-effort.
- GNOME on X11, KDE and XFCE are not tested.
- The OpenVINO GPU path does not work on Intel Arc 140V; CPU is used.
- No NPU or AMD GPU engine yet.

Full list: [docs/KNOWN_LIMITATIONS.md](../KNOWN_LIMITATIONS.md).

## Privacy

[docs/PRIVACY.md](../PRIVACY.md)

## Thanks

Built on faster-whisper, CTranslate2, OpenAI Whisper and Distil-Whisper models, PortAudio, GTK and libadwaita. See [docs/LICENSING.md](../LICENSING.md).
