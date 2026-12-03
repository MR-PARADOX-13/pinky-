# Troubleshooting

If you installed the snap, use `pinky-ai.pinky-flow` instead of `pinky-flow`, and the service unit is `snap.pinky-ai.pinky-flow-service` instead of `pinky-flow`. (The snap is not tested yet; these names follow snapd's naming rules.)

## No sound, or the wrong microphone

1. Check the microphone in **Settings > Sound > Input**. Speak and watch the level bar.
2. Flow uses the system default input unless you tell it otherwise. List the devices it can see:

       .venv/bin/python -m flow.audio.devices

3. To pick a different one, set `PINKY_INPUT_DEVICE` to part of its name (for example `Mic1`) in the service's environment, then restart the service. For the source install, run `systemctl --user edit pinky-flow`, add the lines below, then `systemctl --user restart pinky-flow`:

       [Service]
       Environment=PINKY_INPUT_DEVICE=Mic1

   (A `.env` file only works if the optional `python-dotenv` package from the assistant extra is installed.) TODO (owner): there is no documented way to choose the microphone inside the snap yet.

4. Snap only: make sure the microphone permission is connected:

       snap connections pinky-ai | grep audio-record
       sudo snap connect pinky-ai:audio-record

Recording stops by itself after 120 seconds, or if the microphone stops sending audio.

## The shortcut does nothing

The shortcut only sends a message to the background service. If the service is not running, nothing happens.

    pinky-flow state

- `idle (mode: ...)`: the service is running. Check the shortcut (next section).
- `Could not connect to Pinky Flow service`: the service is not running. Check it:

      systemctl --user status pinky-flow
      systemctl --user restart pinky-flow

  If it was never installed, run `scripts/flow/install-systemd-service.sh`. To run it by hand for testing: `.venv/bin/pinky-flow-service`.

Then check the shortcut exists in **Settings > Keyboard > View and Customize Shortcuts > Custom Shortcuts** as **Pinky Flow Toggle**. If not, run `pinky-flow setup-hotkey`.

You can always start and stop dictation without the shortcut: `pinky-flow toggle`.

## Shortcut conflict

`pinky-flow setup-hotkey` refuses keys that GNOME or another custom shortcut already uses, and lists who uses them. Pick another key:

    pinky-flow setup-hotkey '<Super><Alt>s'

`--force` binds the key anyway. Only use it if you know the other binding is unused, because both actions may fire.

If an old version of Flow bound **Ctrl+D** through the desktop's shortcut portal (this broke Ctrl+D in terminals), restarting the service releases it:

    systemctl --user restart pinky-flow

If it still persists: `systemctl --user restart xdg-desktop-portal xdg-desktop-portal-gnome`. This drops every app's portal sessions, not only Flow's.

## Text is not typed automatically

Automatic typing only happens in **insert** mode:

    pinky-flow mode           # shows the current mode
    pinky-flow mode insert

When it cannot type, Flow puts the text on the clipboard and shows a notification with the reason:

| Notification reason | What to do |
|---|---|
| automatic typing not set up | Run `pinky-flow setup-insert` and approve the dialog. |
| focused field looks like a password field | Intended. Flow never types into password fields. Paste by hand if you really mean to. |
| could not set the clipboard | Make sure `wl-clipboard` (Wayland) or `xclip` (X11) is installed. |
| portal: ... | The desktop refused or the saved permission is stale. Run `pinky-flow setup-insert --revoke`, then `pinky-flow setup-insert` again. |

Test it with `pinky-flow setup-insert --test`.

Automatic typing has only been tried on GNOME on Wayland, and not in every app. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## "no speech model installed"

Flow does not ship with a model and never downloads one by itself. Download one:

    pinky-flow models download base.en
    pinky-flow models use base.en

`pinky-flow models list` shows what is downloaded and which is active (`*`). If a download was interrupted, run the same download command again. If a model still fails to load, delete and download it again:

    pinky-flow models delete base.en
    pinky-flow models download base.en

## Transcription is slow

1. Use a smaller model: `tiny.en` or `base.en` (see [QUICKSTART.md](QUICKSTART.md#2-get-a-speech-model-1-to-3-minutes)).
2. Run the hardware report. It shows which engine and device were picked and why, and runs a short benchmark:

       pinky-flow diagnose

3. `large-v3-turbo` is about 1.6 GB and is slow on most laptops without a supported GPU.
4. The first dictation after starting the service loads the model, so it takes longer than the rest.

## Recording indicator

**Blank white boxes in a screen corner.** That is the old (pre-release) indicator. Install the current one and log out and back in:

    scripts/flow/install-shell-extension.sh

To remove the boxes right away: `gnome-extensions disable pinky-flow-indicator@pinky.local`.

**The indicator looks or behaves like an older version after updating.** GNOME Shell keeps running the extension code it loaded at login. Log out and back in; disabling and enabling the extension is not enough.

**Nothing appears when you dictate.** Check that the extension is active and the service is running:

    gnome-extensions info pinky-flow-indicator@pinky.local
    systemctl --user status pinky-flow

The indicator is hidden while idle by design, and while a fullscreen app is in front unless `"show_fullscreen": true` is set. To keep it visible while idle, put `{"idle_visible": true}` in `~/.config/pinky/indicator.json`, then turn the extension off and on (settings are read when it is enabled).

**"Pinky Flow stopped".** The service exited during a dictation. Start it again with `systemctl --user start pinky-flow` and check its log (below).

## Collecting logs for a bug report

The service logs to the systemd user journal. It does **not** log your dictated text, only how many characters were produced.

    journalctl --user -u pinky-flow --since "15 min ago" --no-pager

Snap: `journalctl --user -u snap.pinky-ai.pinky-flow-service --since "15 min ago" --no-pager`

Also include:

    pinky-flow diagnose --json

Read both before you paste them anywhere. Do **not** paste output from `pinky-flow watch`: it prints your transcripts.

For the recording indicator: `journalctl --user _COMM=gnome-shell --since "15 min ago" | grep -i pinky`

## Reset everything

This keeps your downloaded models.

    systemctl --user stop pinky-flow
    rm -r ~/.config/pinky
    systemctl --user start pinky-flow

Flow recreates default settings on the next start. You will need to select a model again (`pinky-flow models use ...`) and re-run `pinky-flow setup-insert` if you used insert mode.

To also remove models and the shortcut, see [INSTALL.md](INSTALL.md#uninstall).
