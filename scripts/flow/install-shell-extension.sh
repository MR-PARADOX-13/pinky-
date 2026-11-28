#!/usr/bin/env bash
# Installs and enables the Pinky Flow recording indicator (GNOME Shell
# extension, GJS/ESM, GNOME 45+ API). On Wayland, GNOME Shell can't be
# restarted in place (no Alt+F2 r), so a *brand new* extension's code
# isn't loaded until you log out and back in - `gnome-extensions enable`
# below still registers it for next login even if this session can't
# run it immediately. Re-running this script after editing the
# extension's files does NOT need a logout: disable/enable (or just
# logout/login) reloads it.
set -euo pipefail

UUID="pinky-flow-indicator@pinky.local"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST_DIR="$HOME/.local/share/gnome-shell/extensions/$UUID"

mkdir -p "$DEST_DIR"
cp "$REPO_DIR/gnome-extension/metadata.json" "$DEST_DIR/"
cp "$REPO_DIR/gnome-extension/extension.js" "$DEST_DIR/"
cp "$REPO_DIR/gnome-extension/stylesheet.css" "$DEST_DIR/"

gnome-extensions enable "$UUID" || true

echo "Installed to $DEST_DIR"
echo "Enabled (or will be, if this session can't load a brand-new extension without logging out)."
echo "Check:    gnome-extensions info $UUID"
echo "Errors:   journalctl --user _COMM=gnome-shell --since '5 min ago' | grep -i pinky"
