#!/usr/bin/env bash
set -euo pipefail

cd ~/hybrid-voice-agent

echo "=============================================="
echo "       ORGANISING PINKY REPOSITORY"
echo "=============================================="

# --------------------------------------------------
# Create repository structure
# --------------------------------------------------

mkdir -p \
    archive/versions \
    archive/old_assistants \
    archive/backups \
    assets/audio \
    benchmarks \
    docs \
    models_data/piper \
    scripts/setup \
    scripts/fixes \
    scripts/optimization \
    scripts/runtime \
    tests/legacy

echo "✓ Directory structure created"

# --------------------------------------------------
# Archive old numbered versions
# --------------------------------------------------

version_files=(
    "version0.py"
    "version1.py"
    "version2.py"
    "version2(ENTER-ENTER).py"
    "vesrin2(ENTER-ENTER).py"
    "vesrion3.py"
    "version3.py"
    "version3_1.py"
    "version3_2.py"
    "version3_3.py"
    "version3_4.py"
    "version3_5.py"
    "version3_6.py"
    "version4.py"
)

for file in "${version_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" archive/versions/
        echo "  → archived $file"
    fi
done

# --------------------------------------------------
# Copy potentially important old assistant files
# Do NOT move yet because current code may import them.
# --------------------------------------------------

legacy_files=(
    "hybrid_assistant.py"
    "hybrid_assistant_backup.py"
    "offline_assistant.py"
    "voice_to_text.py"
)

for file in "${legacy_files[@]}"; do
    if [[ -f "$file" ]]; then
        cp -p "$file" archive/old_assistants/
        echo "  → copied $file to archive"
    fi
done

# --------------------------------------------------
# Setup scripts
# --------------------------------------------------

setup_scripts=(
    "setup_kokoro_intel.sh"
    "setup_kokoro_streaming.sh"
    "integrate_kokoro_pinky.sh"
)

for file in "${setup_scripts[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" scripts/setup/
        echo "  → scripts/setup/$file"
    fi
done

# --------------------------------------------------
# Repair / patch scripts
# --------------------------------------------------

fix_scripts=(
    "fix_kokoro_long_text.sh"
    "fix_kokoro_phoneme_sanitizer.sh"
    "patch_kokoro_safe_speak.sh"
    "repair_kokoro_long_response.sh"
    "rollback_kokoro_pinky.sh"
)

for file in "${fix_scripts[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" scripts/fixes/
        echo "  → scripts/fixes/$file"
    fi
done

# --------------------------------------------------
# Optimization scripts
# --------------------------------------------------

optimization_files=(
    "optimize_kokoro_intel.py"
    "optimize_kokoro_intel.sh"
)

for file in "${optimization_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" scripts/optimization/
        echo "  → scripts/optimization/$file"
    fi
done

# --------------------------------------------------
# Benchmarks
# --------------------------------------------------

benchmark_files=(
    "benchmark_kokoro_intel.py"
    "benchmark_kokoro_intel.sh"
)

for file in "${benchmark_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" benchmarks/
        echo "  → benchmarks/$file"
    fi
done

# --------------------------------------------------
# Runtime scripts
# --------------------------------------------------

runtime_scripts=(
    "start_pinky.sh"
    "stop_pinky.sh"
)

for file in "${runtime_scripts[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" scripts/runtime/
        echo "  → scripts/runtime/$file"
    fi
done

# --------------------------------------------------
# Tests
# --------------------------------------------------

test_files=(
    "test_openrouter.py"
    "test_pinky_kokoro.py"
    "test_search.py"
    "test_vad.py"
    "test_voice.py"
    "test_wakeword.py"
    "test_kokoro_generate.py"
    "test_kokoro_gpu_tts.py"
    "test_kokoro_openvino.py"
    "test_kokoro_persistent.py"
    "test_kokoro_phonemes.py"
    "test_kokoro_streaming.py"
    "test_local.py"
)

for file in "${test_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" tests/
        echo "  → tests/$file"
    fi
done

# --------------------------------------------------
# Generated WAV files
# --------------------------------------------------

wav_files=(
    "amy_test.wav"
    "test.wav"
    "kokoro_intel_test.wav"
    "kokoro_intel_test_v2.wav"
    "kokoro_persistent_1.wav"
    "kokoro_persistent_2.wav"
    "kokoro_persistent_3.wav"
)

for file in "${wav_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" assets/audio/
        echo "  → assets/audio/$file"
    fi
done

# --------------------------------------------------
# Piper models
# --------------------------------------------------

piper_files=(
    "en_US-amy-medium.onnx"
    "en_US-amy-medium.onnx.json"
    "en_US-lessac-medium.onnx"
    "en_US-lessac-medium.onnx.json"
)

for file in "${piper_files[@]}"; do
    if [[ -f "$file" ]]; then
        mv "$file" models_data/piper/
        echo "  → models_data/piper/$file"
    fi
done

# --------------------------------------------------
# Existing backups directory
# --------------------------------------------------

if [[ -d backups ]]; then
    cp -a backups/. archive/backups/ 2>/dev/null || true
    echo "✓ Existing backups copied to archive/backups/"
fi

# --------------------------------------------------
# Remove Python caches only
# --------------------------------------------------

find . -type d -name "__pycache__" -prune -exec rm -rf {} +

echo "✓ Python caches cleaned"

# --------------------------------------------------
# Create .gitignore
# --------------------------------------------------

cat > .gitignore <<'EOF'
# -------------------------------------------------
# Python
# -------------------------------------------------
__pycache__/
*.py[cod]
*.pyo
.pytest_cache/
.mypy_cache/
.ruff_cache/

# -------------------------------------------------
# Virtual environments
# -------------------------------------------------
.venv/
venv/
env/
.kokoro-intel-venv/

# -------------------------------------------------
# Secrets
# -------------------------------------------------
.env
.env.*
!.env.example

# -------------------------------------------------
# IDE / OS
# -------------------------------------------------
.vscode/
.idea/
.DS_Store
Thumbs.db

# -------------------------------------------------
# Logs
# -------------------------------------------------
logs/*
!logs/.gitkeep
*.log

# -------------------------------------------------
# Generated audio
# -------------------------------------------------
*.wav
*.mp3
*.flac

# -------------------------------------------------
# Downloaded / generated model binaries
# -------------------------------------------------
models_data/
*.onnx
*.bin

# -------------------------------------------------
# Downloaded research/data
# -------------------------------------------------
data/downloads/
data/papers/

# -------------------------------------------------
# Temporary files
# -------------------------------------------------
*.tmp
*.temp
*.bak
*~
EOF

mkdir -p logs
touch logs/.gitkeep

echo "✓ .gitignore created"

echo
echo "=============================================="
echo "         ORGANISATION COMPLETE"
echo "=============================================="
echo
echo "Root directory now:"
echo

find . -maxdepth 2 \
    -not -path './.git/*' \
    -not -path './.venv/*' \
    -not -path './.kokoro-intel-venv/*' \
    | sort

echo
echo "IMPORTANT:"
echo "1. Run Pinky and verify it still works."
echo "2. Do NOT delete legacy root files yet."
echo "3. Check git status before committing."
echo
