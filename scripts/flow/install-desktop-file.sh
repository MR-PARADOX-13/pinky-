#!/usr/bin/env bash
# Installs packaging/io.github.pinky.Flow.desktop so
# org.freedesktop.host.portal.Registry.Register(app_id, ...) (called by
# PortalHotkeyManager) and GNOME's shortcut-binding dialog can show
# "Pinky Flow" instead of a generic/binary name. Not required for
# shortcuts to work - only for the label. Also installs
# io.github.pinky.FlowUI.desktop (the GTK window, app-grid visible) the
# same way.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST_DIR="$HOME/.local/share/applications"

# GNOME's org.freedesktop.host.portal.Registry (needed for BindShortcuts
# to work at all on a non-Flatpak app - confirmed live: without this it
# fails "An app id is required") resolves Exec= to find the calling
# process's actual binary. A bare command name only resolves if it's on
# $PATH, which a venv script usually isn't - must be the absolute path.
mkdir -p "$DEST_DIR"
for name in Flow FlowUI; do
    bin="pinky-flow-service"
    [ "$name" = "FlowUI" ] && bin="pinky-flow-ui"
    sed "s|^Exec=.*|Exec=$REPO_DIR/.venv/bin/$bin|" \
        "$REPO_DIR/packaging/io.github.pinky.$name.desktop" \
        > "$DEST_DIR/io.github.pinky.$name.desktop"
    echo "Installed $DEST_DIR/io.github.pinky.$name.desktop"
done

ICON_SRC="$REPO_DIR/assets/icons/hicolor"
ICON_DEST="$HOME/.local/share/icons/hicolor"
if [ -d "$ICON_SRC" ]; then
    for size_dir in "$ICON_SRC"/*; do
        [ -d "$size_dir/apps" ] || continue
        size="$(basename "$size_dir")"
        mkdir -p "$ICON_DEST/$size/apps"
        cp "$size_dir/apps/"io.github.pinky.FlowUI*.png "$ICON_DEST/$size/apps/" 2>/dev/null || true
        cp "$size_dir/apps/"pinky-flow*.png "$ICON_DEST/$size/apps/" 2>/dev/null || true
    done
    echo "Installed icons to $ICON_DEST"
fi
update-desktop-database "$DEST_DIR" 2>/dev/null || true
