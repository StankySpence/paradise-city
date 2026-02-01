#!/bin/bash
# Git Poller for Mac Mini
# Pulls repos every 5 minutes, triggers daemon on new tickets

set -e

LOG_DIR="$HOME/DEV/paradise-city/logs"
mkdir -p "$LOG_DIR"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_DIR/git-poller.log"
}

pull_repo() {
    local repo_path="$1"
    local repo_name=$(basename "$repo_path")

    if [[ ! -d "$repo_path/.git" ]]; then
        log "SKIP: $repo_name (not a git repo)"
        return 0
    fi

    cd "$repo_path"

    # Get current commit
    local before=$(git rev-parse HEAD 2>/dev/null || echo "none")

    # Pull changes
    if git pull --ff-only origin main 2>/dev/null || git pull --ff-only origin master 2>/dev/null; then
        local after=$(git rev-parse HEAD)

        if [[ "$before" != "$after" ]]; then
            log "UPDATED: $repo_name ($before -> $after)"
            echo "$repo_name"  # Return updated repo name
        else
            log "OK: $repo_name (no changes)"
        fi
    else
        log "WARN: $repo_name (pull failed, may have local changes)"
    fi
}

main() {
    log "=== Git Poll Started ==="

    # Repos to poll
    REPOS=(
        "$HOME/DEV/paradise-city"
        "$HOME/DEV/finance-sentinel"
    )

    updated_repos=()

    for repo in "${REPOS[@]}"; do
        result=$(pull_repo "$repo")
        if [[ -n "$result" ]]; then
            updated_repos+=("$result")
        fi
    done

    # If paradise-city updated, check for new tickets
    if [[ " ${updated_repos[*]} " =~ " paradise-city " ]]; then
        log "Paradise City updated - daemon will pick up new tickets"
    fi

    log "=== Git Poll Complete ==="
}

main "$@"
