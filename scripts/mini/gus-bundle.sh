#!/bin/bash
# gus-bundle.sh — Package everything Gus needs into a single AirDrop-ready archive
# Run on Dru's MacBook: ./scripts/mini/gus-bundle.sh [--include-secrets]
# Then AirDrop the resulting .tar.gz to Mac Mini

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUNDLE_DIR="/tmp/gus-bundle"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ARCHIVE_NAME="gus-paradise-bundle-${TIMESTAMP}.tar.gz"
OUTPUT_PATH="$HOME/Desktop/${ARCHIVE_NAME}"
INCLUDE_SECRETS=false

if [[ "${1:-}" == "--include-secrets" ]]; then
    INCLUDE_SECRETS=true
fi

echo "========================================="
echo "  Gus Bundle Builder"
echo "  Packaging Paradise City for Mac Mini"
echo "========================================="
echo ""

# Clean previous bundle
rm -rf "$BUNDLE_DIR"
mkdir -p "$BUNDLE_DIR/scripts"
mkdir -p "$BUNDLE_DIR/config"

# --- 1. Setup scripts ---
echo "[1/7] Copying setup scripts..."
cp "$SCRIPT_DIR/gus-preflight.sh"        "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/gus-tailscale-setup.sh"  "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/gus-secrets.env.template" "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/setup-mini.sh"           "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/install-launchagent.sh"  "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/git-poller.sh"           "$BUNDLE_DIR/scripts/"
cp "$SCRIPT_DIR/test-mini-integration.sh" "$BUNDLE_DIR/scripts/"
chmod +x "$BUNDLE_DIR/scripts/"*.sh

# --- 2. Secrets ---
echo "[2/7] Secrets..."
if $INCLUDE_SECRETS; then
    SECRETS_SRC="$REPO_ROOT/.secrets"
    if [[ -f "$SECRETS_SRC" ]]; then
        echo "  Including .secrets (review on Gus before using)"
        cp "$SECRETS_SRC" "$BUNDLE_DIR/config/secrets.env"
        chmod 600 "$BUNDLE_DIR/config/secrets.env"
    else
        echo "  WARN: No .secrets at $SECRETS_SRC — using template"
        cp "$SCRIPT_DIR/gus-secrets.env.template" "$BUNDLE_DIR/config/secrets.env"
    fi
else
    echo "  Skipped (use --include-secrets to include)"
    cp "$SCRIPT_DIR/gus-secrets.env.template" "$BUNDLE_DIR/config/secrets.env"
fi

# --- 3. Docker configs for OpenClaw ---
echo "[3/7] Copying OpenClaw container config..."
mkdir -p "$BUNDLE_DIR/containers/openclaw"
if [[ -d "$REPO_ROOT/jail/containers/openclaw" ]]; then
    cp -r "$REPO_ROOT/jail/containers/openclaw/." "$BUNDLE_DIR/containers/openclaw/"
else
    echo "  WARN: OpenClaw container dir not found"
fi

# --- 4. LaunchAgent plist ---
echo "[4/7] Copying LaunchAgent plist..."
if [[ -f "$REPO_ROOT/scripts/mini/com.paradise-city.daemon.plist" ]]; then
    cp "$REPO_ROOT/scripts/mini/com.paradise-city.daemon.plist" "$BUNDLE_DIR/config/"
elif [[ -f "$HOME/Library/LaunchAgents/com.paradise-city.daemon.plist" ]]; then
    cp "$HOME/Library/LaunchAgents/com.paradise-city.daemon.plist" "$BUNDLE_DIR/config/"
else
    echo "  (no plist found — install-launchagent.sh will generate one)"
fi

# --- 5. Ollama model manifest ---
echo "[5/7] Writing Ollama model manifest..."
cat > "$BUNDLE_DIR/config/ollama-models.txt" << 'EOF'
# Required models for Gus — bootstrap.sh pulls these automatically
# Manual: while read -r m; do [[ "$m" =~ ^#|^$ ]] && continue; ollama pull "$m"; done < ollama-models.txt
llama3.2
nomic-embed-text

# Recommended
codellama:7b
deepseek-r1:1.5b
nemotron-3-nano
EOF

# --- 6. Bootstrap script (auto-runner for Gus) ---
echo "[6/7] Creating bootstrap.sh..."
cat > "$BUNDLE_DIR/bootstrap.sh" << 'BOOT'
#!/bin/bash
# bootstrap.sh — Run ON GUS after AirDrop
# Usage: cd ~/Desktop/gus-bundle && ./bootstrap.sh
set -euo pipefail

BUNDLE="$(cd "$(dirname "$0")" && pwd)"

echo "========================================="
echo "  Gus Bootstrap — Paradise City Setup"
echo "========================================="
echo ""

# 1. Tailscale
echo "[1/6] Tailscale..."
if ! command -v tailscale &>/dev/null; then
    bash "$BUNDLE/scripts/gus-tailscale-setup.sh" gus
else
    echo "  Installed. Status:"
    tailscale status 2>/dev/null | head -5 || echo "  Not connected — run: sudo tailscale up --hostname=gus-mini --ssh"
fi
echo ""

# 2. Preflight
echo "[2/6] Preflight check..."
bash "$BUNDLE/scripts/gus-preflight.sh" --quick || {
    echo ""
    echo "Issues found. Fix with: bash $BUNDLE/scripts/gus-preflight.sh --fix"
    read -rp "Continue anyway? [y/N] " ans
    [[ "$ans" != "y" && "$ans" != "Y" ]] && exit 1
}
echo ""

# 3. Secrets
echo "[3/6] Secrets..."
SECRETS_DEST="$HOME/DEV/paradise-city/.secrets"
if [[ -f "$SECRETS_DEST" ]]; then
    echo "  .secrets exists — not overwriting"
else
    mkdir -p "$(dirname "$SECRETS_DEST")"
    cp "$BUNDLE/config/secrets.env" "$SECRETS_DEST"
    chmod 600 "$SECRETS_DEST"
    echo "  Copied → $SECRETS_DEST"
    echo "  REVIEW: nano $SECRETS_DEST"
fi
echo ""

# 4. Ollama models
echo "[4/6] Ollama models..."
if command -v ollama &>/dev/null; then
    while IFS= read -r model; do
        [[ "$model" =~ ^#|^$ || -z "${model// /}" ]] && continue
        model=$(echo "$model" | xargs)
        if ollama list 2>/dev/null | grep -q "^${model}"; then
            echo "  $model — present"
        else
            echo "  Pulling $model..."
            ollama pull "$model"
        fi
    done < "$BUNDLE/config/ollama-models.txt"
else
    echo "  WARN: Ollama not found — install first"
fi
echo ""

# 5. OpenClaw
echo "[5/6] OpenClaw..."
OPENCLAW_DEST="$HOME/DEV/paradise-city/jail/containers/openclaw"
if [[ -d "$BUNDLE/containers/openclaw" ]]; then
    mkdir -p "$OPENCLAW_DEST"
    cp -r "$BUNDLE/containers/openclaw/." "$OPENCLAW_DEST/"
    echo "  Files copied → $OPENCLAW_DEST"
    echo "  Build: cd $OPENCLAW_DEST && docker compose up -d --build"
else
    echo "  No container files in bundle"
fi
echo ""

# 6. Summary
echo "[6/6] Done."
echo ""
echo "========================================="
echo "  Next Steps"
echo "========================================="
echo "  1. Review secrets:    nano $SECRETS_DEST"
echo "  2. Clone repos (if needed):"
echo "       cd ~/DEV && git clone https://github.com/idirectships/paradise-city.git"
echo "  3. Install Paradise City:"
echo "       cd ~/DEV/paradise-city && python3 -m venv .venv && source .venv/bin/activate && pip install -e ."
echo "  4. Build OpenClaw:    cd $OPENCLAW_DEST && docker compose up -d --build"
echo "  5. Full preflight:    bash $BUNDLE/scripts/gus-preflight.sh"
echo "  6. Integration test:  bash ~/DEV/paradise-city/scripts/mini/test-mini-integration.sh"
echo "  7. LaunchAgent:       bash ~/DEV/paradise-city/scripts/mini/install-launchagent.sh install"
echo ""
echo "  From Dru's MacBook:"
echo "    source ~/DEV/paradise-city/scripts/mini/mini-control.sh"
echo "    mini-ping && mini-status"
echo ""
BOOT
chmod +x "$BUNDLE_DIR/bootstrap.sh"

# --- 7. Build archive ---
echo "[7/7] Building archive..."
tar -czf "$OUTPUT_PATH" -C /tmp gus-bundle

# Cleanup
rm -rf "$BUNDLE_DIR"

ARCHIVE_SIZE=$(du -h "$OUTPUT_PATH" | cut -f1)
echo ""
echo "========================================="
echo "  Bundle: $OUTPUT_PATH"
echo "  Size:   $ARCHIVE_SIZE"
echo "========================================="
echo ""
echo "  AirDrop to Mac Mini, then:"
echo "    tar xzf $ARCHIVE_NAME && cd gus-bundle && ./bootstrap.sh"
echo ""
