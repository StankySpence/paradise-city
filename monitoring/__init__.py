"""
Paradise City Monitoring - Health monitoring and alerting system.

This package provides comprehensive monitoring for Paradise City:
- health_daemon: Autonomous health checking daemon
- metrics: Performance metrics collection and Prometheus export
- alerts: Alert management with escalation
- dashboard_api: Flask API endpoints for monitoring data

Usage:
    from monitoring import start_monitoring_daemon
    
    # Start the daemon
    daemon = start_monitoring_daemon()
    
    # Or run from command line
    python -m monitoring.health_daemon --daemon
"""

from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

__version__ = "1.0.0"
__all__ = [
    "HealthDaemon",
    "MetricsCollector",
    "AlertManager",
    "register_monitoring_routes",
    "start_monitoring_daemon",
    "BUILDINGS",
]

# Import main components
try:
    from .health_daemon import HealthDaemon, BUILDINGS
    from .metrics import MetricsCollector, get_metrics_collector
    from .alerts import AlertManager, get_alert_manager
    from .dashboard_api import register_monitoring_routes
    _components_available = True
except ImportError as e:
    _components_available = False
    print(f"Warning: Some monitoring components not available: {e}")


def start_monitoring_daemon(daemonize: bool = False) -> "HealthDaemon":
    """
    Start the health monitoring daemon.
    
    Args:
        daemonize: If True, daemonize the process (Unix-like systems only)
    
    Returns:
        The HealthDaemon instance
    """
    if not _components_available:
        raise ImportError("Monitoring components not available")
    
    daemon = HealthDaemon()
    
    if daemonize:
        import os
        import platform
        
        if platform.system() != "Windows":
            # First fork
            try:
                pid = os.fork()
                if pid > 0:
                    sys.exit(0)
            except OSError as e:
                sys.stderr.write(f"Fork failed: {e}\n")
                sys.exit(1)
            
            # Decouple from parent environment
            os.chdir("/")
            os.setsid()
            os.umask(0)
            
            # Second fork
            try:
                pid = os.fork()
                if pid > 0:
                    sys.exit(0)
            except OSError as e:
                sys.stderr.write(f"Second fork failed: {e}\n")
                sys.exit(1)
    
    return daemon


def get_monitoring_status() -> dict:
    """Get current monitoring status summary."""
    status = {
        "components_available": _components_available,
        "version": __version__,
    }
    
    if _components_available:
        from .health_daemon import PID_FILE
        
        # Check if daemon is running
        if PID_FILE.exists():
            try:
                pid = int(PID_FILE.read_text().strip())
                import os
                os.kill(pid, 0)  # Check if process exists
                status["daemon_running"] = True
                status["daemon_pid"] = pid
            except (ValueError, ProcessLookupError, OSError):
                status["daemon_running"] = False
        else:
            status["daemon_running"] = False
        
        status["buildings_monitored"] = len(BUILDINGS)
        status["buildings"] = list(BUILDINGS.keys())
    
    return status


# CLI entry point
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Paradise City Monitoring")
    parser.add_argument("--status", action="store_true", help="Show monitoring status")
    parser.add_argument("--daemon", action="store_true", help="Start monitoring daemon")
    parser.add_argument("--stop", action="store_true", help="Stop monitoring daemon")
    args = parser.parse_args()
    
    if args.status:
        import json
        print(json.dumps(get_monitoring_status(), indent=2))
    elif args.daemon:
        if not _components_available:
            print("Error: Monitoring components not available")
            sys.exit(1)
        
        daemon = start_monitoring_daemon(daemonize=True)
        daemon.run()
    elif args.stop:
        if not _components_available:
            print("Error: Monitoring components not available")
            sys.exit(1)
        
        from .health_daemon import stop_daemon
        stop_daemon()
    else:
        parser.print_help()
