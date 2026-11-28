#!/usr/bin/env bash
# Installs the pinky-flow user service so it starts at login and
# restarts on failure, instead of needing `pinky-flow-service` run by
# hand in a terminal every session.
set -euo pipefail

DEST_DIR="$HOME/.config/systemd/user"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

mkdir -p "$DEST_DIR"
cp "$REPO_DIR/packaging/pinky-flow.service" "$DEST_DIR/"

systemctl --user daemon-reload
systemctl --user enable --now pinky-flow.service

echo "Installed and started pinky-flow.service."
echo "Check status:  systemctl --user status pinky-flow.service"
echo "Watch logs:    journalctl --user -u pinky-flow.service -f"
