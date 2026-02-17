#!/bin/bash
#
# Paradise City Monitoring - Setup Script
#
# Usage: ./setup_monitoring.sh [--install|--uninstall|--status]
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LAUNCHD_DIR="$HOME/Library/LaunchAgents"
PLIST_NAME="city.paradise.monitoring.plist"
PLIST_PATH="$SCRIPT_DIR/launchd/$PLIST_NAME"
LAUNCHD_PLIST="$LAUNCHD_DIR/$PLIST_NAME"
LOG_DIR="$HOME/.autonomous/paradise-city/logs"

show_help() {
    cat << EOF
Paradise City Monitoring Setup

Usage: $0 [COMMAND]

Commands:
    install     Install the monitoring daemon as a LaunchAgent (macOS)
    uninstall   Uninstall the monitoring daemon
    status      Check daemon status
    logs        View daemon logs
    start       Start the daemon (manual)
    stop        Stop the daemon (manual)

Examples:
    $0 install          # Install and start monitoring
    $0 status           # Check if daemon is running
    $0 logs             # View recent log entries

EOF
}

check_macos() {
    if [[ "$OSTYPE" != "darwin"* ]]; then
        echo "Error: LaunchAgent installation is for macOS only."
        echo "For Linux, use the systemd service file in monitoring/systemd/"
        exit 1
    fi
}

install_daemon() {
    check_macos
    
    echo "Installing Paradise City Monitoring Daemon..."
    
    # Create log directory
    mkdir -p "$LOG_DIR"
    
    # Create LaunchAgents directory if needed
    mkdir -p "$LAUNCHD_DIR"
    
    # Copy plist file
    if [[ -f "$PLIST_PATH" ]]; then
        cp "$PLIST_PATH" "$LAUNCHD_PLIST"
        echo "✓ Copied LaunchAgent plist"
    else
        echo "Error: Plist file not found at $PLIST_PATH"
        exit 1
    fi
    
    # Update plist with actual user path
    sed -i '' "s|/Users/gus|$HOME|g" "$LAUNCHD_PLIST"
    
    # Load the LaunchAgent
    launchctl load "$LAUNCHD_PLIST" 2>/dev/null || true
    
    echo "✓ LaunchAgent loaded"
    echo "✓ Monitoring daemon will start automatically on login"
    echo ""
    echo "To check status: $0 status"
    echo "To view logs: $0 logs"
    
    # Start immediately
    start_daemon
}

uninstall_daemon() {
    check_macos
    
    echo "Uninstalling Paradise City Monitoring Daemon..."
    
    # Unload if loaded
    if [[ -f "$LAUNCHD_PLIST" ]]; then
        launchctl unload "$LAUNCHD_PLIST" 2>/dev/null || true
        rm "$LAUNCHD_PLIST"
        echo "✓ Removed LaunchAgent"
    fi
    
    # Also kill any running daemon process
    pkill -f "health_daemon.py" 2>/dev/null || true
    
    echo "✓ Daemon stopped and uninstalled"
}

check_status() {
    echo "Paradise City Monitoring Status"
    echo "================================"
    echo ""
    
    # Check if daemon is running
    PID_FILE="$HOME/.autonomous/paradise-city/health_daemon.pid"
    if [[ -f "$PID_FILE" ]]; then
        PID=$(cat "$PID_FILE" 2>/dev/null)
        if kill -0 "$PID" 2>/dev/null; then
            echo "✓ Daemon is running (PID: $PID)"
            
            # Get process info
            ps -p "$PID" -o pid,etime,%cpu,%mem,command 2>/dev/null || true
        else
            echo "✗ Daemon PID file exists but process not running"
        fi
    else
        echo "✗ Daemon is not running"
    fi
    
    echo ""
    
    # Check LaunchAgent status on macOS
    if [[ "$OSTYPE" == "darwin"* ]]; then
        if [[ -f "$LAUNCHD_PLIST" ]]; then
            echo "✓ LaunchAgent installed"
            
            # Check if loaded
            if launchctl list | grep -q "city.paradise.monitoring"; then
                echo "✓ LaunchAgent is loaded"
            else
                echo "✗ LaunchAgent is not loaded"
            fi
        else
            echo "✗ LaunchAgent not installed"
            echo "  Run: $0 install"
        fi
    fi
    
    echo ""
    
    # Check log files
    if [[ -f "$LOG_DIR/health.log" ]]; then
        echo "✓ Health log exists"
        echo "  Location: $LOG_DIR/health.log"
        echo "  Size: $(ls -lh "$LOG_DIR/health.log" | awk '{print $5}')"
    else
        echo "✗ Health log not found"
    fi
}

view_logs() {
    echo "Paradise City Monitoring Logs"
    echo "=============================="
    echo ""
    
    if [[ -f "$LOG_DIR/health.log" ]]; then
        echo "Recent health check entries:"
        echo "---"
        tail -50 "$LOG_DIR/health.log"
    else
        echo "No health log found at $LOG_DIR/health.log"
    fi
    
    if [[ -f "$LOG_DIR/health_daemon.err" ]]; then
        echo ""
        echo "Recent error output:"
        echo "---"
        tail -20 "$LOG_DIR/health_daemon.err"
    fi
}

start_daemon() {
    echo "Starting Paradise City Monitoring Daemon..."
    
    if [[ "$OSTYPE" == "darwin"* ]]; then
        if [[ -f "$LAUNCHD_PLIST" ]]; then
            launchctl load "$LAUNCHD_PLIST" 2>/dev/null || true
            echo "✓ Daemon started via LaunchAgent"
        else
            echo "LaunchAgent not installed. Running manually..."
            cd "$REPO_DIR"
            python3 monitoring/health_daemon.py &
            echo "✓ Daemon started manually (PID: $!)"
        fi
    else
        # Linux - run directly
        cd "$REPO_DIR"
        nohup python3 monitoring/health_daemon.py > /dev/null 2>&1 &
        echo "✓ Daemon started (PID: $!)"
    fi
}

stop_daemon() {
    echo "Stopping Paradise City Monitoring Daemon..."
    
    # Try to stop via LaunchAgent
    if [[ "$OSTYPE" == "darwin"* ]] && [[ -f "$LAUNCHD_PLIST" ]]; then
        launchctl unload "$LAUNCHD_PLIST" 2>/dev/null || true
    fi
    
    # Kill any remaining processes
    pkill -f "health_daemon.py" 2>/dev/null || true
    
    # Remove PID file
    rm -f "$HOME/.autonomous/paradise-city/health_daemon.pid"
    
    echo "✓ Daemon stopped"
}

# Main
COMMAND="${1:-status}"

case "$COMMAND" in
    install)
        install_daemon
        ;;
    uninstall)
        uninstall_daemon
        ;;
    status)
        check_status
        ;;
    logs)
        view_logs
        ;;
    start)
        start_daemon
        ;;
    stop)
        stop_daemon
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo "Unknown command: $COMMAND"
        show_help
        exit 1
        ;;
esac
