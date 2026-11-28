#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/../.."

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

source .venv/bin/activate

echo ""
echo "💗 Starting Pinky..."
echo ""

python main.py
