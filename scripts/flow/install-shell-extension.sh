#!/usr/bin/env bash
# Installs and enables the Pinky Flow recording indicator (GNOME Shell
# extension, GJS/ESM, GNOME 45+ API).
#
# GNOME Shell caches an extension's JavaScript for the whole login session
# (ES modules are imported once), and on Wayland the shell can't be restarted
# in place. So after installing OR UPDATING the extension, log out and back
# in: disable/enable alone keeps running the code loaded at login.
set -euo pipefail

UUID="pinky-flow-indicator@pinky.local"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST_DIR="$HOME/.local/share/gnome-shell/extensions/$UUID"

mkdir -p "$DEST_DIR"
cp "$REPO_DIR/gnome-extension/metadata.json" "$DEST_DIR/"
cp "$REPO_DIR/gnome-extension/extension.js" "$DEST_DIR/"
cp "$REPO_DIR/gnome-extension/stylesheet.css" "$DEST_DIR/"
cp "$REPO_DIR/gnome-extension/indicator.js" "$DEST_DIR/"
mkdir -p "$DEST_DIR/pinky-classic"
cp "$REPO_DIR"/assets/animation/pinky-classic/*.png "$DEST_DIR/pinky-classic/"

gnome-extensions enable "$UUID" || true

echo "Installed to $DEST_DIR"
echo "Enabled. Log out and back in to load this version: GNOME Shell keeps running"
echo "the extension code it loaded at login until then (disable/enable is not enough)."
echo "Check:    gnome-extensions info $UUID"
echo "Errors:   journalctl --user _COMM=gnome-shell --since '5 min ago' | grep -i pinky"
