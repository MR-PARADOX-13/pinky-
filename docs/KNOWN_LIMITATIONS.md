# Known limitations (1.0)

## Not tested yet

- **The snap.** It has not been built or installed yet. Confinement, permissions and automatic typing inside the snap are untested.
- **Desktops other than GNOME on Wayland.** GNOME on X11, KDE Plasma and XFCE are untested ([release/PHASE14_COMPATIBILITY_MATRIX.md](release/PHASE14_COMPATIBILITY_MATRIX.md)).
- **Automatic typing across apps.** The per-app results are tracked in [TEXT_INSERTION_COMPATIBILITY.md](TEXT_INSERTION_COMPATIBILITY.md).
- **The first-run setup window.** New and not yet tested.
- **Model benchmarks.** Only `base` and `base.en` have measured numbers ([BENCHMARKS.md](BENCHMARKS.md)).
- **NVIDIA GPUs.** The CUDA engine is implemented but untested.

## Automatic typing (insert mode)

- Flow pastes through your clipboard. It puts back your previous clipboard **text** after 1 second. If the clipboard held something else (an image, files), that content is replaced and not restored.
- Clipboard managers see every dictation.
- GNOME shows a brief screen-sharing indicator during each paste, because automatic typing uses the desktop's Remote Desktop permission.
- Password-field detection is best-effort. It relies on accessibility information. Chromium and Electron apps only report password fields when desktop accessibility is turned on. Do not rely on it.
- It pastes with Shift+Insert. An app that does not support Shift+Insert will not receive the text (it stays on the clipboard).

## Shortcut

- The shortcut is a GNOME custom shortcut. On other desktops, bind `pinky-flow toggle` yourself in your desktop's keyboard settings.
- The desktop shortcut portal (GlobalShortcuts) is turned off. GNOME bound Ctrl+D instead of the requested key. A fix is in the code but has not been verified on a real desktop.

## Recording indicator

- The GNOME Shell extension declares support for GNOME Shell 50 only.
- It is not packaged in the snap.
- After installing or updating the extension, log out and back in. GNOME Shell keeps the code it loaded at login; disable/enable does not reload it.
- By default the indicator hides while a fullscreen app is in front, including while recording. Set `"show_fullscreen": true` in `~/.config/pinky/indicator.json` to keep it visible.
- "Typed into the app" means the paste keystroke was sent through the desktop portal. The app receiving it is not confirmed.
- Validated in a headless GNOME Shell 50 (screenshots, light/dark, 200% scaling, fullscreen, crash/restart, enable/disable cycles); validation on a physical desktop session is still pending.

## Hardware and engines

- Transcription runs on the CPU by default.
- The OpenVINO GPU path does not work on Intel Arc 140V (it falls back to CPU). OpenVINO on CPU works but was slower than faster-whisper.
- No Intel NPU engine yet.
- No AMD GPU engine yet (whisper.cpp with Vulkan is deferred). AMD machines use the CPU.

See [HARDWARE_COMPATIBILITY.md](HARDWARE_COMPATIBILITY.md) and [ROADMAP.md](../ROADMAP.md).

## Formatting

- Smart-mode rules are English only and heuristic. A list needs "first," with its comma; names are corrected only after "I mean" or "or rather"; "scratch that" only when it stands alone between punctuation. Times written as "3 p.m." (with dots) are not corrected.
- Long dictations (1,000 words) take about 20-50 ms to format, above the 20 ms target.
- Paste original replaces text in place only with the experimental setting, and that path has not been tried in real apps yet; by default it copies to the clipboard.

## Languages

- The English models (`*.en`) are the default, and English is pinned to avoid wrong-language guesses on short clips.
- Other languages, including Telugu, are only possible with the multilingual `large-v3-turbo` model. Telugu accuracy has not been measured ([BENCHMARKS.md](BENCHMARKS.md)).

## Other

- Recording stops automatically after 120 seconds.
- The first dictation after the service starts is slower while the model loads.
- Choosing a non-default microphone is done with an environment variable; there is no setting for it inside the snap yet.
