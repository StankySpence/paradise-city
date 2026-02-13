#!/bin/bash
# Mini Control - Commands for laptop to control Mac Mini
# Add to your laptop's ~/.zshrc:
#   source ~/DEV/paradise-city/scripts/mini/mini-control.sh

# Mac Mini via Tailscale (set by gus-tailscale-setup.sh)
# Override: export MINI_HOST=192.168.x.x  (for local network fallback)
MINI_HOST="${MINI_HOST:-gus-mini}"
MINI_USER="${MINI_USER:-gus}"

# SSH to mini
mini() {
    ssh "$MINI_USER@$MINI_HOST" "$@"
}

# Check what's running on mini
mini-status() {
    echo "=== Mac Mini Status ==="
    ssh "$MINI_USER@$MINI_HOST" 'launchctl list | grep -E "paradise|financesentinel" 2>/dev/null || echo "No services running"'
    echo ""
    echo "=== Recent Activity ==="
    ssh "$MINI_USER@$MINI_HOST" 'tail -5 ~/DEV/paradise-city/logs/daemon.stdout.log 2>/dev/null || echo "No daemon logs"'
}

# View finance sentinel logs
mini-finance-logs() {
    local lines="${1:-50}"
    ssh "$MINI_USER@$MINI_HOST" "tail -$lines ~/DEV/finance-sentinel/logs/*.log 2>/dev/null || echo 'No finance logs'"
}

# View paradise city logs
mini-paradise-logs() {
    local lines="${1:-50}"
    ssh "$MINI_USER@$MINI_HOST" "tail -$lines ~/DEV/paradise-city/logs/daemon.stdout.log 2>/dev/null || echo 'No daemon logs'"
}

# View git poller logs
mini-poller-logs() {
    local lines="${1:-50}"
    ssh "$MINI_USER@$MINI_HOST" "tail -$lines ~/DEV/paradise-city/logs/git-poller.log 2>/dev/null || echo 'No poller logs'"
}

# Restart paradise city daemon
mini-restart-daemon() {
    echo "Restarting Paradise City daemon..."
    ssh "$MINI_USER@$MINI_HOST" 'launchctl unload ~/Library/LaunchAgents/com.paradise-city.daemon.plist 2>/dev/null; launchctl load ~/Library/LaunchAgents/com.paradise-city.daemon.plist'
    echo "Done. Checking status..."
    sleep 2
    mini-status
}

# Restart finance sentinel services
mini-restart-finance() {
    echo "Restarting Finance Sentinel services..."
    ssh "$MINI_USER@$MINI_HOST" '
        launchctl unload ~/Library/LaunchAgents/com.financesentinel.*.plist 2>/dev/null
        launchctl load ~/Library/LaunchAgents/com.financesentinel.*.plist
    '
    echo "Done. Checking status..."
    sleep 2
    mini-status
}

# Force git pull on mini
mini-pull() {
    echo "Forcing git pull on Mini..."
    ssh "$MINI_USER@$MINI_HOST" '
        cd ~/DEV/paradise-city && git pull origin main
        cd ~/DEV/finance-sentinel && git pull origin main
    '
}

# Check Ollama status
mini-ollama() {
    ssh "$MINI_USER@$MINI_HOST" 'ollama list 2>/dev/null || echo "Ollama not running"'
}

# Run a command on mini
mini-run() {
    ssh "$MINI_USER@$MINI_HOST" "$@"
}

# Push changes and trigger mini to pull
mini-deploy() {
    echo "Pushing changes..."
    git push
    echo "Triggering Mini to pull..."
    ssh "$MINI_USER@$MINI_HOST" 'cd ~/DEV/paradise-city && git pull origin main'
    echo "Done!"
}

# Check Tailscale connectivity to mini
mini-ping() {
    tailscale ping "$MINI_HOST" --timeout=3s 2>/dev/null || echo "Cannot reach $MINI_HOST — is Tailscale running on both machines?"
}

# Docker status on mini
mini-docker() {
    ssh "$MINI_USER@$MINI_HOST" 'docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || echo "Docker not running"'
}

echo "Mini control loaded ($MINI_USER@$MINI_HOST). Use 'mini-status' to check."
