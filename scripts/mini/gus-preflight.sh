#!/bin/bash
# =============================================================================
# Gus Preflight Check - Verify Mac Mini is ready for Paradise City
#
# Run this BEFORE deploying Paradise City to validate all dependencies.
# Checks: system tools, Docker, Ollama, Python, Tailscale, network, secrets
#
# Usage:
#   ./gus-preflight.sh          # Full check
#   ./gus-preflight.sh --fix    # Check + auto-install missing deps
#   ./gus-preflight.sh --quick  # Skip slow checks (model pulls, etc)
# =============================================================================

set -euo pipefail

# --- Config ---
FIX_MODE=false
QUICK_MODE=false
for arg in "$@"; do
    case "$arg" in
        --fix)  FIX_MODE=true ;;
        --quick) QUICK_MODE=true ;;
    esac
done

PASS=0; FAIL=0; WARN=0; FIXED=0

# --- Colors ---
R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; B='\033[0;34m'; NC='\033[0m'

pass()  { echo -e "${G}[PASS]${NC} $1"; ((PASS++)); }
fail()  { echo -e "${R}[FAIL]${NC} $1"; ((FAIL++)); }
warn()  { echo -e "${Y}[WARN]${NC} $1"; ((WARN++)); }
info()  { echo -e "${B}[INFO]${NC} $1"; }
fixed() { echo -e "${G}[FIXED]${NC} $1"; ((FIXED++)); }

try_fix() {
    local name="$1"; local cmd="$2"
    if $FIX_MODE; then
        info "Attempting fix: $name..."
        if eval "$cmd" 2>/dev/null; then
            fixed "$name"
            return 0
        else
            fail "$name (fix failed)"
            return 1
        fi
    else
        fail "$name (run with --fix to auto-install)"
        return 1
    fi
}

# =============================================================================
echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║        GUS PREFLIGHT CHECK - Mac Mini            ║"
echo "║        Paradise City Deployment Readiness         ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo "Started: $(date)"
echo "Mode: $(if $FIX_MODE; then echo 'CHECK + FIX'; elif $QUICK_MODE; then echo 'QUICK'; else echo 'FULL CHECK'; fi)"
echo ""

# =============================================================================
# 1. SYSTEM BASICS
# =============================================================================
echo "━━━ 1. System Basics ━━━"

# Architecture
if [[ $(uname -m) == "arm64" ]]; then
    pass "Apple Silicon detected ($(uname -m))"
else
    warn "Not Apple Silicon — MLX won't work, Ollama may be slower"
fi

# macOS version
MACOS_VER=$(sw_vers -productVersion 2>/dev/null || echo "unknown")
pass "macOS $MACOS_VER"

# Disk space (need at least 20GB free for models)
FREE_GB=$(df -g / | tail -1 | awk '{print $4}')
if [[ $FREE_GB -ge 20 ]]; then
    pass "Disk space: ${FREE_GB}GB free"
elif [[ $FREE_GB -ge 10 ]]; then
    warn "Disk space: ${FREE_GB}GB free (20GB+ recommended for models)"
else
    fail "Disk space: ${FREE_GB}GB free (need at least 10GB)"
fi

# RAM
RAM_GB=$(sysctl -n hw.memsize 2>/dev/null | awk '{printf "%.0f", $1/1073741824}')
if [[ $RAM_GB -ge 16 ]]; then
    pass "RAM: ${RAM_GB}GB"
elif [[ $RAM_GB -ge 8 ]]; then
    warn "RAM: ${RAM_GB}GB (16GB+ recommended for local models)"
else
    fail "RAM: ${RAM_GB}GB (need at least 8GB)"
fi

echo ""

# =============================================================================
# 2. PACKAGE MANAGERS & CORE TOOLS
# =============================================================================
echo "━━━ 2. Core Tools ━━━"

# Homebrew
if command -v brew &>/dev/null; then
    pass "Homebrew $(brew --version | head -1 | awk '{print $2}')"
else
    try_fix "Homebrew" '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
fi

# Git
if command -v git &>/dev/null; then
    pass "Git $(git --version | awk '{print $3}')"
else
    try_fix "Git" "brew install git"
fi

# jq
if command -v jq &>/dev/null; then
    pass "jq $(jq --version 2>/dev/null)"
else
    try_fix "jq" "brew install jq"
fi

# curl
if command -v curl &>/dev/null; then
    pass "curl available"
else
    fail "curl missing (should be built-in)"
fi

echo ""

# =============================================================================
# 3. PYTHON
# =============================================================================
echo "━━━ 3. Python ━━━"

# Python 3
if command -v python3 &>/dev/null; then
    PY_VER=$(python3 --version | awk '{print $2}')
    PY_MAJOR=$(echo "$PY_VER" | cut -d. -f1)
    PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)
    if [[ $PY_MAJOR -ge 3 && $PY_MINOR -ge 10 ]]; then
        pass "Python $PY_VER (>=3.10 required)"
    else
        fail "Python $PY_VER (need >=3.10)"
    fi
else
    try_fix "Python 3" "brew install python@3.12"
fi

# uv (Python package manager)
if command -v uv &>/dev/null; then
    pass "uv $(uv --version 2>/dev/null | awk '{print $2}')"
else
    try_fix "uv" 'curl -LsSf https://astral.sh/uv/install.sh | sh && source "$HOME/.cargo/env"'
fi

# pip3
if command -v pip3 &>/dev/null; then
    pass "pip3 available"
else
    warn "pip3 missing (uv is primary, but pip3 useful for global installs)"
fi

echo ""

# =============================================================================
# 4. DOCKER
# =============================================================================
echo "━━━ 4. Docker ━━━"

# Docker CLI
if command -v docker &>/dev/null; then
    pass "Docker CLI $(docker --version 2>/dev/null | awk '{print $3}' | tr -d ',')"
else
    fail "Docker not installed (needed for OpenClaw Mayor)"
fi

# Docker daemon running
if docker info &>/dev/null 2>&1; then
    pass "Docker daemon running"
else
    warn "Docker daemon not running (start Docker Desktop or colima)"
fi

# Docker Compose
if docker compose version &>/dev/null 2>&1; then
    pass "Docker Compose $(docker compose version --short 2>/dev/null)"
elif command -v docker-compose &>/dev/null; then
    pass "docker-compose (legacy) $(docker-compose --version 2>/dev/null | awk '{print $4}' | tr -d ',')"
else
    fail "Docker Compose not available"
fi

echo ""

# =============================================================================
# 5. OLLAMA
# =============================================================================
echo "━━━ 5. Ollama ━━━"

# Ollama binary
if command -v ollama &>/dev/null; then
    pass "Ollama $(ollama --version 2>/dev/null | awk '{print $NF}')"
else
    try_fix "Ollama" "curl -fsSL https://ollama.com/install.sh | sh"
fi

# Ollama server running
if curl -s localhost:11434/api/tags &>/dev/null; then
    MODEL_COUNT=$(curl -s localhost:11434/api/tags | jq '.models | length' 2>/dev/null || echo "0")
    pass "Ollama server running ($MODEL_COUNT models loaded)"

    if ! $QUICK_MODE; then
        # Check required models
        MODELS=$(curl -s localhost:11434/api/tags | jq -r '.models[].name' 2>/dev/null)

        # llama3.2 (quick tasks)
        if echo "$MODELS" | grep -q "llama3.2"; then
            pass "Model: llama3.2 present"
        else
            try_fix "Model: llama3.2" "ollama pull llama3.2:3b"
        fi

        # nomic-embed-text (embeddings)
        if echo "$MODELS" | grep -q "nomic-embed"; then
            pass "Model: nomic-embed-text present"
        else
            try_fix "Model: nomic-embed-text" "ollama pull nomic-embed-text"
        fi

        # codellama (optional but recommended)
        if echo "$MODELS" | grep -q "codellama"; then
            pass "Model: codellama present"
        else
            warn "Model: codellama not installed (optional, for code tasks)"
        fi

        # deepseek (optional)
        if echo "$MODELS" | grep -q "deepseek"; then
            pass "Model: deepseek present"
        else
            warn "Model: deepseek not installed (optional, for formatting)"
        fi

        # nemotron (optional - reasoning)
        if echo "$MODELS" | grep -q "nemotron"; then
            pass "Model: nemotron present"
        else
            warn "Model: nemotron not installed (optional, for reasoning)"
        fi
    fi
else
    warn "Ollama server not running (start with: ollama serve)"
fi

echo ""

# =============================================================================
# 6. TAILSCALE
# =============================================================================
echo "━━━ 6. Tailscale ━━━"

# Tailscale binary
if command -v tailscale &>/dev/null; then
    pass "Tailscale installed"
else
    try_fix "Tailscale" "brew install --cask tailscale"
fi

# Tailscale connected
if tailscale status &>/dev/null 2>&1; then
    TS_IP=$(tailscale ip -4 2>/dev/null || echo "unknown")
    TS_HOSTNAME=$(tailscale status --self --json 2>/dev/null | jq -r '.Self.HostName' 2>/dev/null || echo "unknown")
    pass "Tailscale connected: $TS_HOSTNAME ($TS_IP)"
else
    warn "Tailscale not connected (run: tailscale up)"
fi

# SSH over Tailscale enabled
if tailscale status --self --json 2>/dev/null | jq -e '.Self.CapMap["https://tailscale.com/cap/ssh"]' &>/dev/null; then
    pass "Tailscale SSH enabled"
else
    warn "Tailscale SSH not configured (optional but recommended)"
fi

echo ""

# =============================================================================
# 7. PARADISE CITY REPO
# =============================================================================
echo "━━━ 7. Paradise City ━━━"

PC_DIR="$HOME/DEV/paradise-city"

if [[ -d "$PC_DIR" ]]; then
    pass "Repo exists: $PC_DIR"

    # Check if it's a git repo
    if [[ -d "$PC_DIR/.git" ]]; then
        BRANCH=$(cd "$PC_DIR" && git rev-parse --abbrev-ref HEAD 2>/dev/null)
        COMMIT=$(cd "$PC_DIR" && git rev-parse --short HEAD 2>/dev/null)
        pass "Git repo on branch: $BRANCH ($COMMIT)"
    else
        fail "Not a git repo"
    fi

    # Check uv sync
    if [[ -f "$PC_DIR/.venv/bin/python" ]]; then
        pass "Python venv exists"
    else
        try_fix "Python venv (uv sync)" "cd $PC_DIR && uv sync"
    fi

    # Check key imports
    if ! $QUICK_MODE; then
        if cd "$PC_DIR" && uv run python -c "from embassy import OllamaAdapter; print('OK')" &>/dev/null; then
            pass "Embassy imports work"
        else
            try_fix "Paradise City deps" "cd $PC_DIR && uv sync --all-extras"
        fi
    fi
else
    fail "Paradise City not found at $PC_DIR"
    info "Clone with: git clone https://github.com/idirectships/paradise-city.git ~/DEV/paradise-city"
fi

echo ""

# =============================================================================
# 8. SECRETS & CREDENTIALS
# =============================================================================
echo "━━━ 8. Secrets & Credentials ━━━"

SECRETS_FILE="$HOME/.secrets/MASTER_KEYS.env"

if [[ -f "$SECRETS_FILE" ]]; then
    pass "Secrets file exists"

    # Check permissions
    PERMS=$(stat -f '%A' "$SECRETS_FILE" 2>/dev/null || stat -c '%a' "$SECRETS_FILE" 2>/dev/null)
    if [[ "$PERMS" == "600" ]]; then
        pass "Secrets file permissions: 600 (owner-only)"
    else
        warn "Secrets file permissions: $PERMS (should be 600)"
        if $FIX_MODE; then
            chmod 600 "$SECRETS_FILE"
            fixed "Secrets file permissions set to 600"
        fi
    fi

    # Check required keys (existence only, not values)
    source "$SECRETS_FILE" 2>/dev/null || true

    # Gus NEEDS these
    [[ -n "${CEREBRAS_API_KEY:-}" ]]    && pass "Key: CEREBRAS_API_KEY set"    || fail "Key: CEREBRAS_API_KEY missing"
    [[ -n "${SLACK_BOT_MAYOR:-}" ]]     && pass "Key: SLACK_BOT_MAYOR set"     || fail "Key: SLACK_BOT_MAYOR missing"
    [[ -n "${SLACK_APP_MAYOR:-}" ]]     && pass "Key: SLACK_APP_MAYOR set"     || fail "Key: SLACK_APP_MAYOR missing"
    [[ -n "${SLACK_BOT_CT:-}" ]]        && pass "Key: SLACK_BOT_CT set"        || warn "Key: SLACK_BOT_CT not set"
    [[ -n "${SLACK_BOT_POSTAL:-}" ]]    && pass "Key: SLACK_BOT_POSTAL set"    || warn "Key: SLACK_BOT_POSTAL not set"

    # Gus SHOULD have these
    [[ -n "${GOOGLE_API_KEY:-}" ]]      && pass "Key: GOOGLE_API_KEY set"      || warn "Key: GOOGLE_API_KEY missing (get Gemini plan)"
    [[ -n "${GITHUB_TOKEN_READONLY:-}" ]] && pass "Key: GITHUB_TOKEN_READONLY set" || warn "Key: GITHUB_TOKEN_READONLY missing"

    # Gus should NOT have these (security check)
    if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
        warn "Key: ANTHROPIC_API_KEY present — Gus shouldn't need this (Dru's machine uses Claude Max)"
    fi
    if [[ -n "${VERCEL_TOKEN:-}" ]]; then
        warn "Key: VERCEL_TOKEN present — Gus shouldn't deploy to Vercel"
    fi
else
    fail "Secrets file missing: $SECRETS_FILE"
    info "Create from template: cp gus-secrets.env ~/.secrets/MASTER_KEYS.env && chmod 600 ~/.secrets/MASTER_KEYS.env"
fi

echo ""

# =============================================================================
# 9. DIRECTORY STRUCTURE
# =============================================================================
echo "━━━ 9. Directory Structure ━━━"

REQUIRED_DIRS=(
    "$HOME/.autonomous/paradise-city/postal/inbox"
    "$HOME/.autonomous/paradise-city/postal/tracking"
    "$HOME/.autonomous/paradise-city/controltower/decisions"
    "$HOME/.autonomous/paradise-city/controltower/directives"
    "$HOME/.autonomous/paradise-city/controltower/plans"
    "$HOME/.autonomous/factory/tickets"
    "$HOME/.autonomous/factory/health"
    "$HOME/.secrets"
    "$HOME/DEV/paradise-city/logs"
)

DIRS_MISSING=0
for dir in "${REQUIRED_DIRS[@]}"; do
    if [[ ! -d "$dir" ]]; then
        ((DIRS_MISSING++))
        if $FIX_MODE; then
            mkdir -p "$dir"
            fixed "Created: $dir"
        fi
    fi
done

if [[ $DIRS_MISSING -eq 0 ]]; then
    pass "All ${#REQUIRED_DIRS[@]} required directories exist"
else
    if $FIX_MODE; then
        pass "Created $DIRS_MISSING missing directories"
    else
        fail "$DIRS_MISSING directories missing (run with --fix to create)"
    fi
fi

echo ""

# =============================================================================
# 10. NETWORK & PORTS
# =============================================================================
echo "━━━ 10. Network & Ports ━━━"

# Check if key ports are available or in use by expected services
check_port() {
    local port=$1 name=$2
    if lsof -i ":$port" &>/dev/null; then
        local proc=$(lsof -i ":$port" -t 2>/dev/null | head -1)
        local pname=$(ps -p "$proc" -o comm= 2>/dev/null || echo "unknown")
        info "Port $port ($name): in use by $pname"
    else
        pass "Port $port ($name): available"
    fi
}

check_port 11434 "Ollama"
check_port 8100 "Suggestions API"
check_port 8080 "Control Tower API"

echo ""

# =============================================================================
# SUMMARY
# =============================================================================
echo "╔══════════════════════════════════════════════════╗"
echo "║                   SUMMARY                        ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo -e "  ${G}PASS:${NC}  $PASS"
echo -e "  ${R}FAIL:${NC}  $FAIL"
echo -e "  ${Y}WARN:${NC}  $WARN"
if [[ $FIXED -gt 0 ]]; then
echo -e "  ${G}FIXED:${NC} $FIXED"
fi
echo ""

if [[ $FAIL -eq 0 ]]; then
    echo -e "${G}✓ Gus is ready for Paradise City deployment${NC}"
    echo ""
    echo "Next: Run the integration tests"
    echo "  cd ~/DEV/paradise-city && ./scripts/mini/test-mini-integration.sh"
    exit 0
elif [[ $FAIL -le 3 ]]; then
    echo -e "${Y}⚠ Almost ready — $FAIL issue(s) to fix${NC}"
    if ! $FIX_MODE; then
        echo "  Re-run with --fix to auto-install missing deps"
    fi
    exit 1
else
    echo -e "${R}✗ Not ready — $FAIL issues need attention${NC}"
    if ! $FIX_MODE; then
        echo "  Re-run with --fix to auto-install missing deps"
    fi
    exit 1
fi
