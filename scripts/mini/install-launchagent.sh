#!/bin/bash
# Install Paradise City LaunchAgent
#
# Usage:
#   ./install-launchagent.sh
#   ./install-launchagent.sh uninstall

set -e

PLIST_NAME="com.paradise-city.daemon"
PLIST_SRC="$(dirname "$0")/${PLIST_NAME}.plist"
PLIST_DST="$HOME/Library/LaunchAgents/${PLIST_NAME}.plist"

case "${1:-install}" in
    install)
        echo "Installing LaunchAgent..."

        # Create log directory
        mkdir -p ~/.autonomous/paradise-city/logs

        # Copy plist
        cp "$PLIST_SRC" "$PLIST_DST"

        # Load agent
        launchctl load "$PLIST_DST"

        echo "LaunchAgent installed and started"
        echo "Check status: launchctl list | grep paradise"
        echo "View logs: tail -f ~/.autonomous/paradise-city/logs/daemon.*.log"
        ;;

    uninstall)
        echo "Uninstalling LaunchAgent..."

        # Unload if loaded
        launchctl unload "$PLIST_DST" 2>/dev/null || true

        # Remove plist
        rm -f "$PLIST_DST"

        echo "LaunchAgent removed"
        ;;

    status)
        if launchctl list | grep -q "$PLIST_NAME"; then
            echo "LaunchAgent is running"
            launchctl list | grep "$PLIST_NAME"
        else
            echo "LaunchAgent is not running"
        fi
        ;;

    *)
        echo "Usage: $0 [install|uninstall|status]"
        exit 1
        ;;
esac
