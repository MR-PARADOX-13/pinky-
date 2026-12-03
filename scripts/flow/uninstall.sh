#!/usr/bin/env bash
# Removes what the scripts/flow/install-*.sh scripts installed: the systemd
# user service, the GNOME Shell indicator, the app launchers and icons, and
# the Pinky Flow keyboard shortcut (other custom shortcuts are kept).
#
# Keeps your settings (~/.config/pinky) and downloaded models unless you pass
# --purge. Never touches the repository or its .venv. Safe to run twice.
set -uo pipefail

PURGE=0
[ "${1:-}" = "--purge" ] && PURGE=1

UUID="pinky-flow-indicator@pinky.local"
SLOT_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/pinky-flow-toggle/"
MEDIA_KEYS="org.gnome.settings-daemon.plugins.media-keys"
CUSTOM="org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

# 1. Service
if [ -f "$HOME/.config/systemd/user/pinky-flow.service" ]; then
    systemctl --user disable --now pinky-flow.service 2>/dev/null
    rm -f "$HOME/.config/systemd/user/pinky-flow.service"
    systemctl --user daemon-reload 2>/dev/null
    echo "Removed the pinky-flow user service."
fi

# 2. Shell extension (its code stays loaded until you log out)
if [ -d "$HOME/.local/share/gnome-shell/extensions/$UUID" ]; then
    gnome-extensions disable "$UUID" 2>/dev/null
    rm -rf "$HOME/.local/share/gnome-shell/extensions/$UUID"
    echo "Removed the recording indicator (fully gone after you log out)."
fi

# 3. Launchers and icons
rm -f "$DATA/applications/io.github.pinky.Flow.desktop" "$DATA/applications/io.github.pinky.FlowUI.desktop"
rm -f "$DATA"/icons/hicolor/*/apps/io.github.pinky.FlowUI*.png "$DATA"/icons/hicolor/*/apps/pinky-flow*.png
update-desktop-database "$DATA/applications" 2>/dev/null || true  # shared cache: refresh, never delete

# 4. Keyboard shortcut: drop only our slot from the list, then clear its keys
if command -v gsettings >/dev/null && gsettings list-schemas 2>/dev/null | grep -qx "$MEDIA_KEYS"; then
    current="$(gsettings get "$MEDIA_KEYS" custom-keybindings)"
    if [[ "$current" == *"$SLOT_PATH"* ]]; then
        remaining="$(python3 -c 'import ast,sys; p=ast.literal_eval(sys.argv[1].removeprefix("@as ")); print([x for x in p if x != sys.argv[2]])' "$current" "$SLOT_PATH")"
        gsettings set "$MEDIA_KEYS" custom-keybindings "$remaining"
        for key in name command binding; do
            gsettings reset "$CUSTOM:$SLOT_PATH" "$key"
        done
        echo "Removed the Pinky Flow keyboard shortcut."
    fi
fi

# 5. Optional: settings and models
if [ "$PURGE" = 1 ]; then
    rm -rf "$HOME/.config/pinky" "$DATA/pinky"
    echo "Deleted settings (~/.config/pinky) and models ($DATA/pinky)."
else
    echo "Kept settings (~/.config/pinky) and models ($DATA/pinky). Use --purge to delete them."
fi
echo "Done. The repository folder and its .venv were not touched."
