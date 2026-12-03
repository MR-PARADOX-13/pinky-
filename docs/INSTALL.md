# Installing Pinky Flow

Pinky Flow targets Ubuntu with GNOME. The steps below are written for Ubuntu 24.04 or newer. Only Ubuntu 26.04 with GNOME 50 on Wayland has been used so far.

## Option A: snap (not published yet)

The snap is named `pinky-ai`. It has **not been built or tested yet**, and the name is not registered. Treat this section as a plan.

### From the Snap Store (after publication)

    sudo snap install pinky-ai

### From a local build

    sudo snap install --dangerous ./pinky-ai_1.0.0_amd64.snap

`--dangerous` is needed because a local build is not signed by the store.

### Connect permissions

The microphone permission is not connected automatically. Connect it, and the GNOME settings permission used by `setup-hotkey`:

    sudo snap connect pinky-ai:audio-record
    sudo snap connect pinky-ai:gsettings

### Command names inside the snap

Snap apps are prefixed with the snap name, so the commands are `pinky-ai.pinky-flow`, `pinky-ai.pinky-flow-ui` and `pinky-ai.pinky-flow-service`. The rest of the docs use the short names.

TODO (owner): decide whether to request store aliases so `pinky-flow` works directly.

### What the snap does not include

The GNOME Shell recording indicator extension is not packaged in the snap. To get the floating indicator, install it from source (step 5 below). TODO (owner): confirm this before release.

## Option B: from source

### 1. System packages

    sudo apt install python3-venv libportaudio2 \
        libdbus-1-dev pkg-config libcairo2-dev libgirepository-2.0-dev \
        gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-atspi-2.0 \
        wl-clipboard xclip libnotify-bin

- `libdbus-1-dev`, `pkg-config`, `libcairo2-dev`, `libgirepository-2.0-dev`: needed to build `dbus-python` and `PyGObject`.
- `gir1.2-gtk-4.0`, `gir1.2-adw-1`: needed at runtime by the window (`pinky-flow-ui`).
- `gir1.2-atspi-2.0`: lets Flow skip password fields in insert mode.
- `wl-clipboard` (Wayland) or `xclip` (X11): clipboard access.
- `libnotify-bin`: desktop notifications.

### 2. Python environment

Python 3.12 or newer. From the repository root:

    python3 -m venv .venv
    .venv/bin/pip install -e ".[dbus]"

- `pip install -e .` alone gives you the engine and the `pinky-flow` CLI (for `diagnose` and `models`), but not the service or the window.
- `.[dbus]` adds the D-Bus service and the GTK window.
- `.[openvino-stt]` adds the optional OpenVINO engine. It is not the default; it was slower than faster-whisper in testing (see [BENCHMARKS.md](BENCHMARKS.md)).
- `.[assistant]` is only for the separate Pinky chat assistant. Flow does not need it.

### 3. Background service

    scripts/flow/install-systemd-service.sh

This installs `~/.config/systemd/user/pinky-flow.service`, starts it, and starts it again at each login. Check it with:

    systemctl --user status pinky-flow

### 4. App launcher and icons

    scripts/flow/install-desktop-file.sh

Adds "Pinky Flow" to your app grid.

### 5. Recording indicator (GNOME Shell extension)

    scripts/flow/install-shell-extension.sh

The extension declares support for GNOME Shell 50 only.

**Log out and back in after installing or updating it.** GNOME Shell keeps running the extension code it loaded at login; turning the extension off and on again does not load new code.

The indicator is hidden while idle. Optional settings go in `~/.config/pinky/indicator.json` (all keys optional; bad values fall back to the default and are reported in the shell journal):

    {"position": "bottom-center", "size": 96, "margin": 32, "idle_visible": false,
     "sensitivity": 1.0, "glow": 1.0, "speed": 1.0, "shadow": true,
     "reduced_motion": "system", "success_ms": 2500, "error_ms": 3500,
     "show_fullscreen": false}

`position` is one of `bottom-center`, `bottom-left`, `bottom-right`, `top-center`, `top-left`, `top-right`, `center-left`, `center-right`; `right`, `left`, `top` and `bottom` alone mean the middle of that edge. `sensitivity` scales the microphone level the waves follow. `show_fullscreen: true` keeps the indicator visible over fullscreen apps. `reduced_motion` is `system`, `on` or `off` (or `true`/`false`). camelCase spellings (`showFullscreen`, `reducedMotion`) work too; unknown keys are reported in the shell journal. Changes apply the next time the extension is enabled.

### 6. Shortcut

    .venv/bin/pinky-flow setup-hotkey

Binds Super+Alt+D. See [QUICKSTART.md](QUICKSTART.md).

## First run

Open **Pinky Flow** from the app grid (or run `pinky-flow-ui`). A first-run setup window walks you through:

1. A model recommendation for your hardware, then the download with progress. You can import a model folder you already have instead.
2. A microphone check.
3. Setting up the shortcut.
4. Optional automatic typing setup (a one-time desktop permission dialog).
5. A test dictation.

The first-run window is new and not yet tested. If it does not work for you, use the commands in [QUICKSTART.md](QUICKSTART.md); they do the same steps.

Model download is the only step that uses the network.

## Uninstall

### Snap

    sudo snap remove pinky-ai

This removes the app and the snap's own data. Add `--purge` to skip the automatic snapshot of that data.

### From source

1. Stop and remove the service:

       systemctl --user disable --now pinky-flow.service
       rm ~/.config/systemd/user/pinky-flow.service
       systemctl --user daemon-reload

2. Remove the shell extension:

       gnome-extensions disable pinky-flow-indicator@pinky.local
       rm -r ~/.local/share/gnome-shell/extensions/pinky-flow-indicator@pinky.local

3. Remove the launchers:

       rm ~/.local/share/applications/io.github.pinky.Flow.desktop \
          ~/.local/share/applications/io.github.pinky.FlowUI.desktop

4. Delete the repository folder (and its `.venv`).

### Both: settings, models and the shortcut

These live outside the snap and the repository, so remove them by hand.

- Settings (vocabulary, replacements, mode, active model, automatic-typing permission):

      rm -r ~/.config/pinky

- Speech models:

      rm -r "${XDG_DATA_HOME:-$HOME/.local/share}/pinky/models"

  Inside the snap, both of these live under the snap's own home (`~/snap/pinky-ai/`) and are removed by `snap remove`.

- The shortcut: open **Settings > Keyboard > View and Customize Shortcuts > Custom Shortcuts** and remove **Pinky Flow Toggle**. Or from a terminal:

      dconf reset -f /org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/pinky-flow-toggle/
      gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings

  Then run `gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "[...]"` with the same list minus the `pinky-flow-toggle` entry. Keep your other shortcuts in the list.

- The automatic-typing permission: `pinky-flow setup-insert --revoke` forgets it (or delete `~/.config/pinky/insert-portal-token`).
