# Pinky Flow privacy policy

Applies to: Pinky Flow 1.0 (the `pinky-ai` snap and the source install).
Last updated: TODO (owner: set the date at publication).
Contact: TODO (owner: add a contact address or issue tracker URL).

## Summary

Pinky Flow turns your speech into text on your own computer. It does not send your audio, your text or any usage data anywhere. It has no account, no API key and no telemetry.

## What Pinky Flow collects

Nothing. The developer receives no data from the app.

## Audio

- Audio is recorded only between when you start and stop dictation.
- It is held in memory only and is never saved to disk.
- It is discarded after it is transcribed, or when you cancel.

## Transcribed text

- Text is created on your computer by a local speech model.
- It is delivered the way you choose: copied to the clipboard, pasted into the app you are using, or shown in the Pinky Flow window for you to copy.
- For "paste original instead", the last dictation's unformatted transcript is kept in memory for 2 minutes after delivery (Preferences → Privacy, 10–600 s, or off), or until the next dictation starts. It is never written to disk.
- Preferences are saved in `~/.config/pinky/settings.json` (settings only, never dictated text).
- It is not saved to a history file.
- It is not written to logs. Logs only record how many characters were produced.

Things outside Pinky Flow's control that you should know about:

- Other apps can read the clipboard. If you use a clipboard manager, it will see each dictation.
- The finished text is announced on your desktop session bus (D-Bus) so the Pinky Flow window and indicator can show it. Other programs running as your user on the same desktop session can listen to that bus.

## Network use

- Pinky Flow uses the internet only when **you** ask it to download a speech model. Models come from Hugging Face.
- The background service never connects to the network. In the snap, it has no network permission at all.
- Once a model is downloaded, dictation works fully offline.

## Telemetry

- None.
- The optional OpenVINO engine has its own usage telemetry. Pinky Flow forces it off (`OPENVINO_TELEMETRY_OPTOUT=1`) before OpenVINO loads.

## Files Pinky Flow writes

In `~/.config/pinky/`:

| File | Contents |
|---|---|
| `vocabulary.txt` | Names and terms you want recognised. |
| `replacements.txt` | Your `wrong => right` corrections. |
| `flow-mode.txt` | Your output mode. |
| `active-model.txt` | The model you selected. |
| `hotkey-status.json` | Which shortcut is registered. |
| `insert-portal-token` | The desktop's saved permission for automatic typing. Readable only by you (mode 0600). |

Speech models are stored in `~/.local/share/pinky/models/` (or `$XDG_DATA_HOME/pinky/models/`). In the snap they are in `~/snap/pinky-ai/common/pinky/models/`, which `snap remove` deletes.

In the snap, `~` means the snap's own private home folder (`~/snap/pinky-ai/`), not your real home folder.

## Permissions (snap)

- **Microphone** (`audio-record`): to hear you while dictating.
- **Network** (CLI and window only): to download models when you ask.
- **GNOME settings** (`gsettings`): to add the keyboard shortcut when you run `setup-hotkey`.
- **Remote desktop portal** (asked at run time): only if you turn on automatic typing. Flow requests keyboard input only. You can revoke it with `pinky-flow setup-insert --revoke`.

## Your control

- Delete all settings: remove `~/.config/pinky/`.
- Delete models: `pinky-flow models delete NAME`, or remove the models folder.
- Remove everything: see [INSTALL.md](INSTALL.md#uninstall).

## Voice commands

Pinky Flow recognises exactly two spoken commands: switching to review mode and switching to clipboard mode. It never runs programs or shell commands from speech.

## Changes

Changes to this policy will be listed in [CHANGELOG.md](../CHANGELOG.md).
