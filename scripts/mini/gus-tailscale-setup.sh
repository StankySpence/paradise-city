#!/bin/bash
# =============================================================================
# Tailscale Setup for Gus (Mac Mini) + Dru (MacBook)
#
# Run this on EACH machine. Sets up:
#   - Tailscale install (if missing)
#   - SSH over Tailscale
#   - Hostname configuration
#   - Firewall rules for Paradise City ports
#
# Usage:
#   ./gus-tailscale-setup.sh gus     # On Mac Mini
#   ./gus-tailscale-setup.sh dru     # On MacBook
# =============================================================================

set -euo pipefail

ROLE="${1:-}"
if [[ "$ROLE" != "gus" && "$ROLE" != "dru" ]]; then
    echo "Usage: $0 [gus|dru]"
    echo "  gus  = Mac Mini (Paradise City server)"
    echo "  dru  = MacBook (daily driver)"
    exit 1
fi

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; B='\033[0;34m'; NC='\033[0m'
info()  { echo -e "${B}[INFO]${NC} $1"; }
done_() { echo -e "${G}[DONE]${NC} $1"; }
warn()  { echo -e "${Y}[WARN]${NC} $1"; }

echo ""
echo "═══ Tailscale Setup: $ROLE ═══"
echo ""

# --- 1. Install Tailscale ---
info "Checking Tailscale..."
if command -v tailscale &>/dev/null; then
    done_ "Tailscale already installed"
else
    info "Installing Tailscale via Homebrew..."
    brew install --cask tailscale
    done_ "Tailscale installed"
fi

# --- 2. Start Tailscale ---
info "Checking Tailscale status..."
if tailscale status &>/dev/null 2>&1; then
    TS_IP=$(tailscale ip -4 2>/dev/null)
    TS_HOST=$(tailscale status --self --json 2>/dev/null | jq -r '.Self.HostName' 2>/dev/null || echo "unknown")
    done_ "Connected as: $TS_HOST ($TS_IP)"
else
    info "Starting Tailscale..."
    echo ""
    echo "  A browser window will open for authentication."
    echo "  Log in with your Tailscale account."
    echo ""

    if [[ "$ROLE" == "gus" ]]; then
        # Gus: set hostname explicitly, enable SSH
        tailscale up --hostname=gus-mini --ssh
    else
        # Dru: set hostname, enable SSH
        tailscale up --hostname=dru-macbook --ssh
    fi

    TS_IP=$(tailscale ip -4 2>/dev/null)
    done_ "Connected ($TS_IP)"
fi

# --- 3. Enable SSH over Tailscale ---
info "Configuring SSH access..."

# macOS Remote Login (required for SSH to work)
REMOTE_LOGIN=$(sudo systemsetup -getremotelogin 2>/dev/null | awk '{print $NF}')
if [[ "$REMOTE_LOGIN" != "On" ]]; then
    warn "Remote Login is off. Enable it:"
    echo "  System Settings → General → Sharing → Remote Login → ON"
    echo "  Or: sudo systemsetup -setremotelogin on"
else
    done_ "Remote Login enabled"
fi

# --- 4. Machine-specific config ---
if [[ "$ROLE" == "gus" ]]; then
    echo ""
    info "=== Gus-specific setup ==="

    # Create convenience alias file
    cat > "$HOME/.tailscale-paradise" << 'ALIASES'
# Paradise City Tailscale aliases for Gus
# Source this in ~/.zshrc: source ~/.tailscale-paradise

# Show Tailscale status
alias ts-status="tailscale status"

# Show my Tailscale IP
alias ts-ip="tailscale ip -4"

# Ping Dru's MacBook
alias ts-ping-dru="tailscale ping dru-macbook"
ALIASES

    done_ "Created ~/.tailscale-paradise (source in ~/.zshrc)"

    # Verify Ollama binds to all interfaces (needed for Tailscale access)
    if curl -s localhost:11434/api/tags &>/dev/null; then
        done_ "Ollama accessible on localhost"
        info "If Dru needs direct Ollama access over Tailscale:"
        echo "  Set OLLAMA_HOST=0.0.0.0 in Ollama config"
        echo "  Then Dru can reach it at http://gus-mini:11434"
    fi

elif [[ "$ROLE" == "dru" ]]; then
    echo ""
    info "=== Dru-specific setup ==="

    # Add SSH config for Gus
    SSH_CONFIG="$HOME/.ssh/config"
    mkdir -p "$HOME/.ssh"

    if grep -q "gus-mini" "$SSH_CONFIG" 2>/dev/null; then
        done_ "SSH config for gus-mini already exists"
    else
        cat >> "$SSH_CONFIG" << 'SSHCONFIG'

# Paradise City - Mac Mini (via Tailscale)
Host gus-mini
    HostName gus-mini
    User gus
    # Tailscale handles encryption, but SSH adds auth
    ForwardAgent no
    # No sensitive forwarding
    ForwardX11 no
SSHCONFIG
        done_ "Added gus-mini to ~/.ssh/config"
    fi

    # Test connectivity
    echo ""
    info "Testing connectivity to gus-mini..."
    if tailscale ping gus-mini --timeout=3s &>/dev/null; then
        done_ "Can reach gus-mini over Tailscale"
    else
        warn "Cannot reach gus-mini — is the Mac Mini on and Tailscale running?"
    fi
fi

# --- 5. Summary ---
echo ""
echo "═══ Setup Complete ═══"
echo ""
echo "Machine: $ROLE"
echo "Tailscale IP: $(tailscale ip -4 2>/dev/null || echo 'not connected')"
echo "Hostname: $(tailscale status --self --json 2>/dev/null | jq -r '.Self.HostName' 2>/dev/null || echo 'unknown')"
echo ""

if [[ "$ROLE" == "gus" ]]; then
    echo "From Dru's MacBook, connect with:"
    echo "  ssh gus@gus-mini"
    echo "  mini-status  (after sourcing mini-control.sh)"
elif [[ "$ROLE" == "dru" ]]; then
    echo "Connect to Gus with:"
    echo "  ssh gus-mini"
    echo "  mini-status  (after sourcing mini-control.sh)"
fi
echo ""
