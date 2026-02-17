#!/usr/bin/env python3
"""
Paradise City Health Daemon - Autonomous Health Monitoring System

Runs continuously, checking all buildings every 60 seconds:
- API endpoint health checks
- System resource monitoring (disk, memory, CPU)
- Building status verification
- Alert generation for issues

Usage:
    python health_daemon.py          # Run in foreground
    python health_daemon.py --daemon # Run as daemon
    python health_daemon.py --stop   # Stop running daemon
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import platform
import signal
import sys
import time
import traceback
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import threading
import subprocess
import psutil
import requests

# Setup logging directories
LOG_DIR = Path.home() / ".autonomous" / "paradise-city" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
PID_FILE = Path.home() / ".autonomous" / "paradise-city" / "health_daemon.pid"

# Building definitions with endpoints
BUILDINGS = {
    "controltower": {"port": 5000, "endpoint": "/api/city/state", "critical": True},
    "factory": {"port": 5000, "endpoint": "/api/buildings", "critical": True},
    "customs": {"module": "customs", "critical": True},
    "postal": {"module": "postal", "critical": True},
    "memory": {"module": "memory", "critical": False},
    "museum": {"module": "museum", "critical": False},
    "testtrack": {"module": "testtrack", "critical": False},
    "repairshop": {"module": "repairshop", "critical": False},
    "streetsweeper": {"module": "streetsweeper", "critical": False},
}


class HealthStatus(Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class AlertLevel(Enum):
    """Alert severity levels with escalation."""
    WARNING = "warning"      # Minor issues, notify only
    CRITICAL = "critical"    # Major issues, urgent notification
    EMERGENCY = "emergency"  # System failure, immediate action required


@dataclass
class BuildingHealth:
    """Health status for a single building."""
    name: str
    status: HealthStatus
    response_time_ms: float
    last_check: datetime
    error_message: Optional[str] = None
    uptime_percentage: float = 100.0
    consecutive_failures: int = 0
    
    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "response_time_ms": round(self.response_time_ms, 2),
            "last_check": self.last_check.isoformat(),
            "error_message": self.error_message,
            "uptime_percentage": round(self.uptime_percentage, 2),
            "consecutive_failures": self.consecutive_failures,
        }


@dataclass
class SystemMetrics:
    """System resource metrics."""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_available_mb: float
    disk_percent: float
    disk_free_gb: float
    load_average: tuple[float, float, float]
    
    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "cpu_percent": round(self.cpu_percent, 2),
            "memory_percent": round(self.memory_percent, 2),
            "memory_available_mb": round(self.memory_available_mb, 2),
            "disk_percent": round(self.disk_percent, 2),
            "disk_free_gb": round(self.disk_free_gb, 2),
            "load_average": [round(x, 2) for x in self.load_average],
        }


@dataclass
class HealthCheck:
    """A single health check result."""
    timestamp: datetime
    building_health: dict[str, BuildingHealth]
    system_metrics: SystemMetrics
    overall_status: HealthStatus
    alerts_generated: list[dict] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "building_health": {k: v.to_dict() for k, v in self.building_health.items()},
            "system_metrics": self.system_metrics.to_dict(),
            "overall_status": self.overall_status.value,
            "alerts_generated": self.alerts_generated,
        }


class HealthLogger:
    """Manages health check logging with rotation."""
    
    def __init__(self, log_dir: Path = LOG_DIR):
        self.log_dir = log_dir
        self.log_file = log_dir / "health.log"
        self.max_size_mb = 10
        self.max_files = 5
        
        # Setup structured logging
        self.logger = logging.getLogger("paradise.health")
        self.logger.setLevel(logging.DEBUG)
        
        # File handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            self.log_file,
            maxBytes=self.max_size_mb * 1024 * 1024,
            backupCount=self.max_files,
        )
        file_handler.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
    
    def log_check(self, check: HealthCheck):
        """Log a health check result."""
        healthy_count = sum(
            1 for h in check.building_health.values()
            if h.status == HealthStatus.HEALTHY
        )
        total_count = len(check.building_health)
        
        self.logger.info(
            f"Health check: {healthy_count}/{total_count} buildings healthy, "
            f"status={check.overall_status.value}, "
            f"cpu={check.system_metrics.cpu_percent:.1f}%, "
            f"mem={check.system_metrics.memory_percent:.1f}%"
        )
        
        # Log any issues
        for name, health in check.building_health.items():
            if health.status != HealthStatus.HEALTHY:
                self.logger.warning(
                    f"Building {name}: {health.status.value} - {health.error_message or 'No details'}"
                )
    
    def log_alert(self, level: AlertLevel, message: str, details: dict = None):
        """Log an alert."""
        self.logger.warning(f"ALERT [{level.value.upper()}]: {message}")
        if details:
            self.logger.debug(f"Alert details: {json.dumps(details)}")
    
    def log_error(self, message: str, exc_info: bool = False):
        """Log an error."""
        self.logger.error(message, exc_info=exc_info)


class AlertManager:
    """Manages alert generation and escalation."""
    
    # Thresholds
    CPU_WARNING = 70.0
    CPU_CRITICAL = 90.0
    MEMORY_WARNING = 80.0
    MEMORY_CRITICAL = 95.0
    DISK_WARNING = 80.0
    DISK_CRITICAL = 95.0
    RESPONSE_TIME_WARNING = 1000  # ms
    RESPONSE_TIME_CRITICAL = 5000  # ms
    FAILURE_THRESHOLD_WARNING = 2
    FAILURE_THRESHOLD_CRITICAL = 5
    
    def __init__(self, logger: HealthLogger):
        self.logger = logger
        self.alert_history: list[dict] = []
        self.cooldowns: dict[str, datetime] = {}
        self.cooldown_minutes = 5
        
        # Try to import notifications
        try:
            sys.path.insert(0, str(Path.home() / "DEV" / "paradise-city"))
            from notifications import NotificationCenter, AlertSeverity
            self.notification_center = NotificationCenter()
            self.notifications_available = True
        except Exception as e:
            self.notification_center = None
            self.notifications_available = False
            logger.log_error(f"Notifications not available: {e}")
    
    def check_building(self, name: str, health: BuildingHealth) -> Optional[dict]:
        """Check if building health should trigger an alert."""
        alert_key = f"building_{name}"
        
        if self._is_on_cooldown(alert_key):
            return None
        
        alert = None
        
        if health.status == HealthStatus.UNHEALTHY:
            if BUILDINGS.get(name, {}).get("critical", False):
                alert = self._create_alert(
                    AlertLevel.EMERGENCY,
                    f"Critical building {name} is DOWN",
                    f"Building {name} has failed {health.consecutive_failures} consecutive checks. "
                    f"Last error: {health.error_message}",
                    {"building": name, "consecutive_failures": health.consecutive_failures}
                )
            else:
                alert = self._create_alert(
                    AlertLevel.CRITICAL,
                    f"Building {name} is unhealthy",
                    f"Building {name} is not responding properly. Error: {health.error_message}",
                    {"building": name}
                )
            self._set_cooldown(alert_key)
        
        elif health.status == HealthStatus.DEGRADED:
            alert = self._create_alert(
                AlertLevel.WARNING,
                f"Building {name} is degraded",
                f"Building {name} response time is {health.response_time_ms:.0f}ms",
                {"building": name, "response_time_ms": health.response_time_ms}
            )
            self._set_cooldown(alert_key, minutes=15)
        
        return alert
    
    def check_system_metrics(self, metrics: SystemMetrics) -> list[dict]:
        """Check system metrics for alerts."""
        alerts = []
        
        # CPU check
        cpu_key = "system_cpu"
        if not self._is_on_cooldown(cpu_key):
            if metrics.cpu_percent > self.CPU_CRITICAL:
                alerts.append(self._create_alert(
                    AlertLevel.CRITICAL,
                    "System CPU usage critical",
                    f"CPU usage is at {metrics.cpu_percent:.1f}%",
                    {"cpu_percent": metrics.cpu_percent}
                ))
                self._set_cooldown(cpu_key)
            elif metrics.cpu_percent > self.CPU_WARNING:
                alerts.append(self._create_alert(
                    AlertLevel.WARNING,
                    "System CPU usage high",
                    f"CPU usage is at {metrics.cpu_percent:.1f}%",
                    {"cpu_percent": metrics.cpu_percent}
                ))
                self._set_cooldown(cpu_key, minutes=10)
        
        # Memory check
        mem_key = "system_memory"
        if not self._is_on_cooldown(mem_key):
            if metrics.memory_percent > self.MEMORY_CRITICAL:
                alerts.append(self._create_alert(
                    AlertLevel.CRITICAL,
                    "System memory usage critical",
                    f"Memory usage is at {metrics.memory_percent:.1f}%",
                    {"memory_percent": metrics.memory_percent}
                ))
                self._set_cooldown(mem_key)
            elif metrics.memory_percent > self.MEMORY_WARNING:
                alerts.append(self._create_alert(
                    AlertLevel.WARNING,
                    "System memory usage high",
                    f"Memory usage is at {metrics.memory_percent:.1f}%",
                    {"memory_percent": metrics.memory_percent}
                ))
                self._set_cooldown(mem_key, minutes=10)
        
        # Disk check
        disk_key = "system_disk"
        if not self._is_on_cooldown(disk_key):
            if metrics.disk_percent > self.DISK_CRITICAL:
                alerts.append(self._create_alert(
                    AlertLevel.CRITICAL,
                    "System disk usage critical",
                    f"Disk usage is at {metrics.disk_percent:.1f}%",
                    {"disk_percent": metrics.disk_percent}
                ))
                self._set_cooldown(disk_key)
            elif metrics.disk_percent > self.DISK_WARNING:
                alerts.append(self._create_alert(
                    AlertLevel.WARNING,
                    "System disk usage high",
                    f"Disk usage is at {metrics.disk_percent:.1f}%",
                    {"disk_percent": metrics.disk_percent}
                ))
                self._set_cooldown(disk_key, minutes=30)
        
        return alerts
    
    def _create_alert(self, level: AlertLevel, title: str, message: str, details: dict) -> dict:
        """Create an alert dictionary."""
        alert = {
            "id": f"ALT-{int(time.time())}-{hash(title) % 10000:04d}",
            "timestamp": datetime.now().isoformat(),
            "level": level.value,
            "title": title,
            "message": message,
            "details": details,
            "acknowledged": False,
        }
        self.alert_history.append(alert)
        
        # Keep only last 1000 alerts
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-1000:]
        
        # Send notification if available
        if self.notifications_available:
            try:
                from notifications import AlertSeverity
                severity_map = {
                    AlertLevel.WARNING: AlertSeverity.WARNING,
                    AlertLevel.CRITICAL: AlertSeverity.ERROR,
                    AlertLevel.EMERGENCY: AlertSeverity.CRITICAL,
                }
                self.notification_center.send_alert(
                    title=title,
                    message=message,
                    severity=severity_map.get(level, AlertSeverity.WARNING),
                    source="health_daemon",
                )
            except Exception as e:
                self.logger.log_error(f"Failed to send notification: {e}")
        
        return alert
    
    def _is_on_cooldown(self, key: str) -> bool:
        """Check if alert is on cooldown."""
        if key not in self.cooldowns:
            return False
        return datetime.now() < self.cooldowns[key]
    
    def _set_cooldown(self, key: str, minutes: int = None):
        """Set cooldown for an alert key."""
        cooldown = minutes or self.cooldown_minutes
        self.cooldowns[key] = datetime.now() + timedelta(minutes=cooldown)
    
    def get_active_alerts(self, level: AlertLevel = None) -> list[dict]:
        """Get active (unacknowledged) alerts."""
        alerts = [a for a in self.alert_history if not a.get("acknowledged", False)]
        if level:
            alerts = [a for a in alerts if a["level"] == level.value]
        return sorted(alerts, key=lambda x: x["timestamp"], reverse=True)
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert."""
        for alert in self.alert_history:
            if alert["id"] == alert_id:
                alert["acknowledged"] = True
                alert["acknowledged_at"] = datetime.now().isoformat()
                return True
        return False


class HealthDaemon:
    """Main health monitoring daemon."""
    
    CHECK_INTERVAL_SECONDS = 60
    BASE_URL = "http://localhost:5000"
    
    def __init__(self):
        self.logger = HealthLogger()
        self.alert_manager = AlertManager(self.logger)
        self.running = False
        self.check_count = 0
        self.start_time = datetime.now()
        self.last_check: Optional[HealthCheck] = None
        self.check_history: list[HealthCheck] = []
        self.max_history = 1440  # 24 hours at 1 check/minute
        
        # Building uptime tracking
        self.building_uptime: dict[str, dict] = {
            name: {"checks": 0, "failures": 0, "total_response_time": 0}
            for name in BUILDINGS.keys()
        }
    
    def check_building(self, name: str, config: dict) -> BuildingHealth:
        """Check health of a single building."""
        start_time = time.time()
        
        try:
            # Check by HTTP endpoint if available
            if "endpoint" in config:
                url = f"{self.BASE_URL}{config['endpoint']}"
                response = requests.get(url, timeout=10)
                response_time = (time.time() - start_time) * 1000
                
                if response.status_code == 200:
                    status = HealthStatus.HEALTHY
                    error = None
                else:
                    status = HealthStatus.UNHEALTHY
                    error = f"HTTP {response.status_code}"
            
            # Check by module import
            elif "module" in config:
                response_time = (time.time() - start_time) * 1000
                try:
                    # Try to import and get status
                    module_name = f"paradise_city.{config['module']}"
                    __import__(module_name)
                    status = HealthStatus.HEALTHY
                    error = None
                except ImportError:
                    # Try direct import
                    try:
                        __import__(config['module'])
                        status = HealthStatus.HEALTHY
                        error = None
                    except ImportError as e:
                        status = HealthStatus.UNHEALTHY
                        error = f"Module import failed: {e}"
            else:
                response_time = 0
                status = HealthStatus.UNKNOWN
                error = "No check method configured"
            
        except requests.exceptions.ConnectionError as e:
            response_time = (time.time() - start_time) * 1000
            status = HealthStatus.UNHEALTHY
            error = f"Connection refused: {e}"
        except requests.exceptions.Timeout:
            response_time = (time.time() - start_time) * 1000
            status = HealthStatus.DEGRADED
            error = "Request timeout"
        except Exception as e:
            response_time = (time.time() - start_time) * 1000
            status = HealthStatus.UNHEALTHY
            error = f"Check failed: {str(e)}"
        
        # Update uptime tracking
        self.building_uptime[name]["checks"] += 1
        self.building_uptime[name]["total_response_time"] += response_time
        if status == HealthStatus.UNHEALTHY:
            self.building_uptime[name]["failures"] += 1
        
        # Calculate uptime percentage
        total_checks = self.building_uptime[name]["checks"]
        failures = self.building_uptime[name]["failures"]
        uptime_pct = ((total_checks - failures) / total_checks * 100) if total_checks > 0 else 100.0
        
        # Track consecutive failures
        prev_health = self.last_check.building_health.get(name) if self.last_check else None
        consecutive_failures = 0
        if status == HealthStatus.UNHEALTHY:
            consecutive_failures = (prev_health.consecutive_failures + 1) if prev_health else 1
        
        return BuildingHealth(
            name=name,
            status=status,
            response_time_ms=response_time,
            last_check=datetime.now(),
            error_message=error,
            uptime_percentage=uptime_pct,
            consecutive_failures=consecutive_failures,
        )
    
    def check_system_metrics(self) -> SystemMetrics:
        """Get current system metrics."""
        # CPU
        cpu_percent = psutil.cpu_percent(interval=1)
        
        # Memory
        memory = psutil.virtual_memory()
        
        # Disk (root partition)
        disk = psutil.disk_usage('/')
        
        # Load average
        if hasattr(os, 'getloadavg'):
            load_avg = os.getloadavg()
        else:
            load_avg = (0.0, 0.0, 0.0)
        
        return SystemMetrics(
            timestamp=datetime.now(),
            cpu_percent=cpu_percent,
            memory_percent=memory.percent,
            memory_available_mb=memory.available / (1024 * 1024),
            disk_percent=(disk.used / disk.total) * 100,
            disk_free_gb=disk.free / (1024 * 1024 * 1024),
            load_average=load_avg,
        )
    
    def run_check(self) -> HealthCheck:
        """Run a complete health check cycle."""
        self.check_count += 1
        self.logger.logger.debug(f"Starting health check #{self.check_count}")
        
        # Check all buildings
        building_health = {}
        for name, config in BUILDINGS.items():
            health = self.check_building(name, config)
            building_health[name] = health
        
        # Get system metrics
        system_metrics = self.check_system_metrics()
        
        # Determine overall status
        critical_failures = sum(
            1 for h in building_health.values()
            if h.status == HealthStatus.UNHEALTHY and BUILDINGS.get(h.name, {}).get("critical", False)
        )
        
        unhealthy_count = sum(
            1 for h in building_health.values()
            if h.status == HealthStatus.UNHEALTHY
        )
        
        if critical_failures > 0:
            overall_status = HealthStatus.UNHEALTHY
        elif unhealthy_count > 0:
            overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.HEALTHY
        
        # Generate alerts
        alerts = []
        
        # Building alerts
        for name, health in building_health.items():
            alert = self.alert_manager.check_building(name, health)
            if alert:
                alerts.append(alert)
        
        # System metric alerts
        system_alerts = self.alert_manager.check_system_metrics(system_metrics)
        alerts.extend(system_alerts)
        
        # Create check result
        check = HealthCheck(
            timestamp=datetime.now(),
            building_health=building_health,
            system_metrics=system_metrics,
            overall_status=overall_status,
            alerts_generated=alerts,
        )
        
        # Store in history
        self.check_history.append(check)
        if len(self.check_history) > self.max_history:
            self.check_history.pop(0)
        
        self.last_check = check
        
        # Log the check
        self.logger.log_check(check)
        
        # Log any alerts
        for alert in alerts:
            self.logger.log_alert(
                AlertLevel(alert["level"]),
                alert["title"],
                alert["details"]
            )
        
        return check
    
    def run(self):
        """Main daemon loop."""
        self.running = True
        self.logger.logger.info("=" * 60)
        self.logger.logger.info("Paradise City Health Daemon started")
        self.logger.logger.info(f"Monitoring {len(BUILDINGS)} buildings")
        self.logger.logger.info(f"Check interval: {self.CHECK_INTERVAL_SECONDS}s")
        self.logger.logger.info("=" * 60)
        
        # Write PID file
        PID_FILE.write_text(str(os.getpid()))
        
        try:
            while self.running:
                try:
                    self.run_check()
                except Exception as e:
                    self.logger.log_error(f"Error during health check: {e}", exc_info=True)
                
                # Sleep until next check
                for _ in range(self.CHECK_INTERVAL_SECONDS):
                    if not self.running:
                        break
                    time.sleep(1)
                    
        except KeyboardInterrupt:
            self.logger.logger.info("Received interrupt signal")
        finally:
            self.shutdown()
    
    def shutdown(self):
        """Graceful shutdown."""
        self.running = False
        self.logger.logger.info("Health daemon shutting down")
        
        # Remove PID file
        if PID_FILE.exists():
            PID_FILE.unlink()
        
        # Log final stats
        uptime = datetime.now() - self.start_time
        self.logger.logger.info(f"Total checks performed: {self.check_count}")
        self.logger.logger.info(f"Daemon uptime: {uptime}")
    
    def get_status(self) -> dict:
        """Get current daemon status."""
        return {
            "running": self.running,
            "start_time": self.start_time.isoformat(),
            "uptime_seconds": (datetime.now() - self.start_time).total_seconds(),
            "check_count": self.check_count,
            "buildings_monitored": len(BUILDINGS),
            "last_check": self.last_check.to_dict() if self.last_check else None,
        }
    
    def get_metrics(self) -> dict:
        """Get current metrics for all buildings."""
        if not self.last_check:
            return {}
        
        return {
            "timestamp": datetime.now().isoformat(),
            "buildings": {
                name: health.to_dict()
                for name, health in self.last_check.building_health.items()
            },
            "system": self.last_check.system_metrics.to_dict(),
            "overall_status": self.last_check.overall_status.value,
        }


def daemonize():
    """Daemonize the process (Unix-like systems)."""
    if platform.system() == "Windows":
        return
    
    try:
        pid = os.fork()
        if pid > 0:
            sys.exit(0)
    except OSError as e:
        sys.stderr.write(f"Fork #1 failed: {e}\n")
        sys.exit(1)
    
    os.chdir("/")
    os.setsid()
    os.umask(0)
    
    try:
        pid = os.fork()
        if pid > 0:
            sys.exit(0)
    except OSError as e:
        sys.stderr.write(f"Fork #2 failed: {e}\n")
        sys.exit(1)
    
    # Redirect file descriptors
    sys.stdout.flush()
    sys.stderr.flush()
    
    with open('/dev/null', 'r') as f:
        os.dup2(f.fileno(), sys.stdin.fileno())
    with open('/dev/null', 'a+') as f:
        os.dup2(f.fileno(), sys.stdout.fileno())
    with open('/dev/null', 'a+') as f:
        os.dup2(f.fileno(), sys.stderr.fileno())


def stop_daemon():
    """Stop a running daemon."""
    if not PID_FILE.exists():
        print("No PID file found. Daemon may not be running.")
        return False
    
    try:
        pid = int(PID_FILE.read_text().strip())
        os.kill(pid, signal.SIGTERM)
        print(f"Sent stop signal to daemon (PID {pid})")
        
        # Wait for process to stop
        for _ in range(10):
            try:
                os.kill(pid, 0)
                time.sleep(0.5)
            except ProcessLookupError:
                print("Daemon stopped successfully")
                return True
        
        print("Daemon did not stop gracefully, forcing...")
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return True
        
    except (ValueError, ProcessLookupError):
        print("Daemon process not found")
        PID_FILE.unlink(missing_ok=True)
        return False
    except Exception as e:
        print(f"Error stopping daemon: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Paradise City Health Daemon")
    parser.add_argument("--daemon", action="store_true", help="Run as daemon")
    parser.add_argument("--stop", action="store_true", help="Stop running daemon")
    parser.add_argument("--status", action="store_true", help="Check daemon status")
    args = parser.parse_args()
    
    if args.stop:
        stop_daemon()
        return
    
    if args.status:
        if PID_FILE.exists():
            try:
                pid = int(PID_FILE.read_text().strip())
                os.kill(pid, 0)
                print(f"Daemon is running (PID {pid})")
            except (ValueError, ProcessLookupError):
                print("PID file exists but process not running")
        else:
            print("Daemon is not running")
        return
    
    if args.daemon:
        print("Starting daemon...")
        daemonize()
    
    daemon = HealthDaemon()
    
    # Setup signal handlers
    def signal_handler(signum, frame):
        daemon.shutdown()
        sys.exit(0)
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    daemon.run()


if __name__ == "__main__":
    main()
