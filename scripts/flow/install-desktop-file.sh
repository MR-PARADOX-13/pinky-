#!/usr/bin/env bash
# Installs packaging/io.github.pinky.Flow.desktop so
# org.freedesktop.host.portal.Registry.Register(app_id, ...) (called by
# PortalHotkeyManager) and GNOME's shortcut-binding dialog can show
# "Pinky Flow" instead of a generic/binary name. Not required for
# shortcuts to work - only for the label.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEST_DIR="$HOME/.local/share/applications"
SERVICE_BIN="$REPO_DIR/.venv/bin/pinky-flow-service"

# GNOME's org.freedesktop.host.portal.Registry (needed for BindShortcuts
# to work at all on a non-Flatpak app - confirmed live: without this it
# fails "An app id is required") resolves Exec= to find the calling
# process's actual binary. A bare command name only resolves if it's on
# $PATH, which a venv script usually isn't - must be the absolute path.
mkdir -p "$DEST_DIR"
sed "s|^Exec=.*|Exec=$SERVICE_BIN|" \
    "$REPO_DIR/packaging/io.github.pinky.Flow.desktop" \
    > "$DEST_DIR/io.github.pinky.Flow.desktop"
update-desktop-database "$DEST_DIR" 2>/dev/null || true

echo "Installed $DEST_DIR/io.github.pinky.Flow.desktop"
