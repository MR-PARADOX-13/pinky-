#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo
echo "============================================================"
echo "   PINKY — GitHub Preparation"
echo "============================================================"
echo

# ------------------------------------------------------------
# 1. Safety checks
# ------------------------------------------------------------

[[ -f main.py ]] || { echo "❌ main.py not found"; exit 1; }
[[ -f requirements.txt ]] || { echo "❌ requirements.txt not found"; exit 1; }

# ------------------------------------------------------------
# 2. Create archive directories
# ------------------------------------------------------------

mkdir -p archive/backups
mkdir -p archive/old_assistants
mkdir -p archive/versions
mkdir -p archive/dev_backups

# ------------------------------------------------------------
# 3. Move development backup files
# ------------------------------------------------------------

echo "🧹 Moving backup artifacts..."

while IFS= read -r -d '' file; do
    [[ "$file" == ./archive/* ]] && continue

    base="$(basename "$file")"
    destination="archive/dev_backups/$base"

    if [[ -e "$destination" ]]; then
        destination="archive/dev_backups/${base}.$(date +%Y%m%d_%H%M%S)"
    fi

    mv "$file" "$destination"
    echo "   ✓ $file → $destination"
done < <(
    find . -type f \
        \( \
            -name "*.bak" \
            -o -name "*.bak-*" \
            -o -name "*.backup" \
            -o -name "*.backup.*" \
            -o -name "*.broken" \
            -o -name "*.broken-*" \
        \) \
        -not -path "./archive/*" \
        -print0
)

echo "✓ Backup cleanup complete"
echo

# ------------------------------------------------------------
# 4. Archive legacy assistant files
# ------------------------------------------------------------

echo "📦 Checking legacy files..."

for file in \
    hybrid_assistant.py \
    hybrid_assistant_backup.py \
    offline_assistant.py \
    voice_to_text.py
do
    if [[ -f "$file" ]]; then
        mv "$file" archive/old_assistants/
        echo "   ✓ Archived $file"
    fi
done

echo

# ------------------------------------------------------------
# 5. Archive old versions still at root
# ------------------------------------------------------------

shopt -s nullglob

for file in version*.py vesrin*.py vesrion*.py; do
    if [[ -f "$file" ]]; then
        mv "$file" archive/versions/
        echo "   ✓ Archived $file"
    fi
done

shopt -u nullglob

echo

# ------------------------------------------------------------
# 6. Remove Python caches
# ------------------------------------------------------------

echo "🧹 Cleaning Python caches..."

find . \
    -type d \
    -name "__pycache__" \
    -not -path "./archive/*" \
    -prune \
    -exec rm -rf {} +

find . \
    -type f \
    \( -name "*.pyc" -o -name "*.pyo" \) \
    -not -path "./archive/*" \
    -delete

echo "✓ Python caches removed"
echo

# ------------------------------------------------------------
# 7. Create .gitignore
# ------------------------------------------------------------

echo "📝 Creating .gitignore..."

cat > .gitignore <<'EOF'
# ============================================================
# Pinky Hybrid Voice Agent
# ============================================================

# Secrets
.env
.env.*
!.env.example

*.pem
*.key
*.secret
secrets/
credentials/
credentials.json
service-account.json

# Python
__pycache__/
*.py[cod]
*.pyo
*.pyd
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/

# Virtual environments
.venv/
venv/
env/
ENV/
.kokoro-intel-venv/

# Logs
logs/
*.log

# Generated audio
*.wav
*.mp3
*.flac
*.ogg
*.m4a

# Databases
*.db
*.sqlite
*.sqlite3

# Runtime/generated data
data/screenshots/
data/recordings/
data/tmp/
data/downloads/
data/papers/
data/cache/

# AI model binaries
*.onnx
*.onnx.data
*.bin
*.pt
*.pth
*.safetensors
*.gguf
*.ggml

# Model directories
models/kokoro-82m-int8-ov/
models_data/

# Temporary files
*.tmp
*.temp
*.swp
*.swo
*~

# IDE
.vscode/
.idea/
*.code-workspace

# OS
.DS_Store
Thumbs.db

# Historical development files
archive/

# Generated exports
*.zip
*.tar
*.tar.gz
EOF

echo "✓ .gitignore created"
echo

# ------------------------------------------------------------
# 8. Create safe environment template
# ------------------------------------------------------------

echo "📝 Creating .env.example..."

cat > .env.example <<'EOF'
# OpenRouter API key
# Put your real key in .env, NOT here.
OPENROUTER_API_KEY=
EOF

echo "✓ .env.example created"
echo

# ------------------------------------------------------------
# 9. Directory markers
# ------------------------------------------------------------

touch data/.gitkeep
touch data/documents/.gitkeep
touch data/screenshots/.gitkeep
touch docs/.gitkeep
touch assets/.gitkeep
touch logs/.gitkeep

echo "✓ Directory markers created"
echo

# ------------------------------------------------------------
# 10. Check local .env
# ------------------------------------------------------------

if [[ -f .env ]]; then
    echo "🔐 Local .env detected"
    echo "   ✓ It will remain on your computer"
    echo "   ✓ It is ignored by Git"
else
    echo "⚠️  .env does not exist"
    echo "   Pinky will not have an OpenRouter key locally."
fi

echo

# ------------------------------------------------------------
# 11. Secret scanner
# ------------------------------------------------------------

echo "🔐 Scanning project source for exposed secrets..."

secret_found=0

patterns=(
    'sk-or-v1-[A-Za-z0-9_-]{20,}'
    'AIza[0-9A-Za-z_-]{20,}'
    'github_pat_[A-Za-z0-9_]{20,}'
    'ghp_[A-Za-z0-9]{20,}'
)

for pattern in "${patterns[@]}"; do
    if grep -RInE \
        --exclude-dir=.git \
        --exclude-dir=.venv \
        --exclude-dir=.kokoro-intel-venv \
        --exclude-dir=archive \
        --exclude-dir=models \
        --exclude-dir=models_data \
        --exclude-dir=logs \
        --exclude='.env' \
        --exclude='.env.*' \
        --exclude='*.wav' \
        --exclude='*.onnx' \
        --exclude='*.bin' \
        --exclude='*.gguf' \
        --exclude='github_prepare_pinky.sh' \
        "$pattern" . >/tmp/pinky_secret_scan.txt 2>/dev/null; then

        echo
        echo "❌ POSSIBLE SECRET FOUND:"
        cat /tmp/pinky_secret_scan.txt
        secret_found=1
    fi
done

rm -f /tmp/pinky_secret_scan.txt

if [[ "$secret_found" -eq 1 ]]; then
    echo
    echo "============================================================"
    echo "❌ SECURITY CHECK FAILED"
    echo "============================================================"
    echo
    echo "Remove the exposed secret before committing."
    exit 1
fi

echo "✓ No obvious exposed API keys found in source"
echo

# ------------------------------------------------------------
# 12. Verify .env is ignored
# ------------------------------------------------------------

if [[ -f .env ]]; then
    echo "🔎 Verifying .env is ignored..."

    if git check-ignore -q .env 2>/dev/null; then
        echo "✓ .env is correctly ignored"
    else
        echo "❌ .env is NOT ignored!"
        exit 1
    fi
fi

echo

# ------------------------------------------------------------
# 13. Python syntax check
# ------------------------------------------------------------

echo "🐍 Checking Python syntax..."

python -m compileall -q \
    main.py \
    config.py \
    core \
    models \
    voice \
    kokoro_intel \
    tools \
    skills

echo "✓ Python syntax check passed"
echo

# ------------------------------------------------------------
# 14. Initialize Git
# ------------------------------------------------------------

if [[ ! -d .git ]]; then
    echo "🗂️  Initializing Git..."
    git init
else
    echo "✓ Git already initialized"
fi

echo

# ------------------------------------------------------------
# 15. Check Git identity
# ------------------------------------------------------------

if ! git config user.name >/dev/null 2>&1; then
    echo "⚠️ Git user.name is not configured."
    echo
    echo 'Run: git config --global user.name "Your Name"'
    exit 1
fi

if ! git config user.email >/dev/null 2>&1; then
    echo "⚠️ Git user.email is not configured."
    echo
    echo 'Run: git config --global user.email "you@example.com"'
    exit 1
fi

# ------------------------------------------------------------
# 16. Stage files
# ------------------------------------------------------------

echo "📋 Staging files..."

git add .

echo "✓ Files staged"
echo

# ------------------------------------------------------------
# 17. Check for forbidden staged files
# ------------------------------------------------------------

echo "🔍 Checking staged files..."

bad=0

while IFS= read -r file; do
    case "$file" in
        .env|.env.*)
            echo "❌ SECRET FILE: $file"
            bad=1
            ;;
        *.onnx|*.bin|*.pt|*.pth|*.gguf|*.ggml|*.safetensors)
            echo "❌ MODEL FILE: $file"
            bad=1
            ;;
        *.wav|*.mp3|*.flac|*.ogg)
            echo "❌ AUDIO FILE: $file"
            bad=1
            ;;
        *.db|*.sqlite|*.sqlite3)
            echo "❌ DATABASE FILE: $file"
            bad=1
            ;;
    esac
done < <(git diff --cached --name-only)

if [[ "$bad" -eq 1 ]]; then
    echo
    echo "❌ Forbidden files are staged."
    git reset
    exit 1
fi

echo "✓ No forbidden files staged"
echo

# ------------------------------------------------------------
# 18. Check staged file size
# ------------------------------------------------------------

echo "📦 Checking large files..."

large=0

while IFS= read -r file; do
    [[ -f "$file" ]] || continue

    size=$(stat -c%s "$file" 2>/dev/null || echo 0)

    if [[ "$size" -gt 50*1024*1024 ]]; then
        echo "❌ Larger than 50 MB: $file"
        large=1
    fi
done < <(git diff --cached --name-only)

if [[ "$large" -eq 1 ]]; then
    echo
    echo "❌ Large files detected."
    git reset
    exit 1
fi

echo "✓ No files larger than 50 MB"
echo

# ------------------------------------------------------------
# 19. Show EXACT files that will be committed
# ------------------------------------------------------------

echo
echo "============================================================"
echo "   FILES THAT WILL BE COMMITTED"
echo "============================================================"
echo

git diff --cached --name-status

echo
echo "============================================================"
echo "   COMMIT STATISTICS"
echo "============================================================"
echo

git diff --cached --stat

echo

# ------------------------------------------------------------
# 20. Final confirmation
# ------------------------------------------------------------

echo "============================================================"
echo "   FINAL CHECK"
echo "============================================================"
echo
echo "Your local .env remains available to Pinky."
echo "Your API key will NOT be committed."
echo
echo "Nothing will be pushed to GitHub by this script."
echo

read -r -p "Create the first commit? [y/N]: " answer

if [[ ! "$answer" =~ ^[Yy]$ ]]; then
    echo
    echo "⏹️ Commit cancelled."
    echo "Files remain staged."
    exit 0
fi

# ------------------------------------------------------------
# 21. First commit
# ------------------------------------------------------------

echo
echo "🚀 Creating first commit..."

git commit -m "Initial commit: Pinky hybrid voice agent"

echo
echo "============================================================"
echo "   ✓ FIRST COMMIT CREATED"
echo "============================================================"
echo

git status

echo
git log -1 --oneline

echo
echo "============================================================"
echo "   DONE"
echo "============================================================"
echo
echo "Pinky is now committed locally."
echo
echo "Your .env/API key remains local."
echo "No GitHub push has happened yet."
echo
echo "Next step: connect this repository to GitHub and push."
echo "============================================================"
