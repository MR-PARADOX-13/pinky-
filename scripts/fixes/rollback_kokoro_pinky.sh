#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$HOME/hybrid-voice-agent"
cd "$PROJECT_DIR"

LATEST_BACKUP="$(
    find "$PROJECT_DIR/backups" \
        -maxdepth 1 \
        -type d \
        -name 'kokoro_integration_*' \
        -printf '%T@ %p\n' 2>/dev/null \
    | sort -nr \
    | head -n 1 \
    | cut -d' ' -f2-
)"

if [[ -z "${LATEST_BACKUP:-}" ]]; then
    echo "❌ No Kokoro integration backup found."
    exit 1
fi

echo "Restoring:"
echo "$LATEST_BACKUP"
echo

if [[ -f "$LATEST_BACKUP/tts.py" ]]; then
    cp -a "$LATEST_BACKUP/tts.py" "$PROJECT_DIR/voice/tts.py"
    echo "✓ Restored voice/tts.py"
fi

if [[ -f "$LATEST_BACKUP/kokoro_tts.py" ]]; then
    cp -a "$LATEST_BACKUP/kokoro_tts.py" "$PROJECT_DIR/voice/kokoro_tts.py"
    echo "✓ Restored voice/kokoro_tts.py"
fi

echo
echo "✓ Rollback complete."
