#!/usr/bin/env bash
# Fallback hotkey: a GNOME custom shortcut calling the Toggle D-Bus
# method directly via gdbus (no Python startup cost), for when the
# xdg-desktop-portal GlobalShortcuts registration in
# flow/hotkeys/portal.py isn't available or wasn't approved.
#
# Usage: scripts/flow/install-hotkey-fallback.sh ['<Super><Alt>d']
set -euo pipefail

BINDING="${1:-<Super><Alt>d}"
SLOT_ID="pinky-flow-toggle"

SCHEMA_LIST="org.gnome.settings-daemon.plugins.media-keys"
BINDING_SCHEMA="org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
BASE_PATH="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
SLOT_PATH="$BASE_PATH/$SLOT_ID/"
NAME="Pinky Flow Toggle"
COMMAND="gdbus call --session --dest io.github.pinky.Flow --object-path /io/github/pinky/Flow --method io.github.pinky.Flow.Toggle"

existing="$(gsettings get "$SCHEMA_LIST" custom-keybindings)"

if [[ "$existing" != *"$SLOT_ID"* ]]; then
    if [[ "$existing" == "@as []" || "$existing" == "[]" ]]; then
        new_list="['$SLOT_PATH']"
    else
        # Append to whatever custom shortcuts already exist - never clobber them.
        new_list="${existing%]}, '$SLOT_PATH']"
    fi
    gsettings set "$SCHEMA_LIST" custom-keybindings "$new_list"
fi

gsettings set "$BINDING_SCHEMA:$SLOT_PATH" name "$NAME"
gsettings set "$BINDING_SCHEMA:$SLOT_PATH" command "$COMMAND"
gsettings set "$BINDING_SCHEMA:$SLOT_PATH" binding "$BINDING"

echo "Custom shortcut installed: $BINDING -> pinky-flow toggle (via gdbus, no Python startup)."
echo "Verify/rebind in GNOME Settings -> Keyboard -> View and Customize Shortcuts -> Custom Shortcuts."
echo "Requires the service to be running (pinky-flow-service, or the systemd user unit)."
