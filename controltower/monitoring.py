#!/usr/bin/env python3
"""
Control Tower Monitoring System

Comprehensive monitoring, metrics collection, alerting, and anomaly detection
for Control Tower operations.
"""

import json
import sqlite3
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from statistics import mean, stdev
from typing import Callable, Optional

# Configuration
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
METRICS_DB = CONTROLTOWER_ROOT / "metrics.db"
ALERTS_LOG = CONTROLTOWER_ROOT / "alerts.jsonl"
ANOMALIES_LOG = CONTROLTOWER_ROOT / "anomalies.jsonl"


class MetricType(Enum):
    """Types of metrics we track."""

    COUNTER = "counter"  # Incrementing count
    GAUGE = "gauge"  # Point-in-time value
    HISTOGRAM = "histogram"  # Distribution of values
    TIMER = "timer"  # Duration measurements


class AlertSeverity(Enum):
    """Alert severity levels."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Metric:
    """A single metric measurement."""

    name: str
    value: float
    metric_type: MetricType
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    tags: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "value": self.value,
            "type": self.metric_type.value,
            "timestamp": self.timestamp,
            "tags": self.tags,
        }


@dataclass
class Alert:
    """An alert triggered by monitoring."""

    alert_id: str
    severity: AlertSeverity
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    context: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "alert_id": self.alert_id,
            "severity": self.severity.value,
            "message": self.message,
            "metric_name": self.metric_name,
            "metric_value": self.metric_value,
            "threshold": self.threshold,
            "timestamp": self.timestamp,
            "context": self.context,
        }


@dataclass
class Anomaly:
    """An anomaly detected in metrics."""

    anomaly_id: str
    metric_name: str
    observed_value: float
    expected_range: tuple[float, float]
    deviation_sigma: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    context: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "anomaly_id": self.anomaly_id,
            "metric_name": self.metric_name,
            "observed_value": self.observed_value,
            "expected_range": list(self.expected_range),
            "deviation_sigma": self.deviation_sigma,
            "timestamp": self.timestamp,
            "context": self.context,
        }


class MetricsCollector:
    """Collects and stores metrics."""

    def __init__(self, db_path: Path = METRICS_DB):
        self.db_path = db_path
        self._init_db()
        self.in_memory_metrics: dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))

    def _init_db(self):
        """Initialize metrics database."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                value REAL NOT NULL,
                type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                tags TEXT
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_name_timestamp
            ON metrics (name, timestamp)
        """)

        conn.commit()
        conn.close()

    def record(self, metric: Metric):
        """Record a metric."""
        # Store in memory for fast access
        self.in_memory_metrics[metric.name].append(metric)

        # Store in database for persistence
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO metrics (name, value, type, timestamp, tags)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                metric.name,
                metric.value,
                metric.metric_type.value,
                metric.timestamp,
                json.dumps(metric.tags),
            ),
        )

        conn.commit()
        conn.close()

    def get_recent(self, metric_name: str, limit: int = 100) -> list[Metric]:
        """Get recent metrics for a given name."""
        metrics = list(self.in_memory_metrics.get(metric_name, []))
        return metrics[-limit:]

    def get_stats(self, metric_name: str, window_minutes: int = 60) -> dict:
        """Get statistics for a metric over a time window."""
        cutoff = datetime.now() - timedelta(minutes=window_minutes)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT value FROM metrics
            WHERE name = ? AND timestamp >= ?
            ORDER BY timestamp DESC
        """,
            (metric_name, cutoff.isoformat()),
        )

        values = [row[0] for row in cursor.fetchall()]
        conn.close()

        if not values:
            return {}

        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "mean": mean(values),
            "stdev": stdev(values) if len(values) > 1 else 0,
        }


class AlertManager:
    """Manages alerts and thresholds."""

    def __init__(self, log_path: Path = ALERTS_LOG):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.thresholds: dict[str, dict] = {}
        self.alert_callbacks: list[Callable[[Alert], None]] = []
        self._load_default_thresholds()

    def _load_default_thresholds(self):
        """Load default alert thresholds."""
        self.thresholds = {
            "escalation_rate": {
                "warning": 0.1,  # 10% escalation rate
                "error": 0.25,  # 25% escalation rate
                "critical": 0.5,  # 50% escalation rate
            },
            "plan_iteration_count": {
                "warning": 4,
                "error": 5,
                "critical": 6,
            },
            "routing_time_ms": {
                "warning": 1000,
                "error": 2000,
                "critical": 5000,
            },
            "plan_generation_time_ms": {
                "warning": 5000,
                "error": 10000,
                "critical": 30000,
            },
            "directive_failure_rate": {
                "warning": 0.05,
                "error": 0.15,
                "critical": 0.30,
            },
        }

    def set_threshold(self, metric_name: str, severity: AlertSeverity, value: float):
        """Set an alert threshold."""
        if metric_name not in self.thresholds:
            self.thresholds[metric_name] = {}
        self.thresholds[metric_name][severity.value] = value

    def check_thresholds(self, metric: Metric) -> Optional[Alert]:
        """Check if a metric exceeds thresholds."""
        if metric.name not in self.thresholds:
            return None

        thresholds = self.thresholds[metric.name]

        # Check from most severe to least
        for severity in [AlertSeverity.CRITICAL, AlertSeverity.ERROR, AlertSeverity.WARNING]:
            threshold_value = thresholds.get(severity.value)
            if threshold_value is not None and metric.value >= threshold_value:
                alert = Alert(
                    alert_id=f"ALERT-{int(time.time() * 1000)}",
                    severity=severity,
                    message=f"{metric.name} exceeded {severity.value} threshold",
                    metric_name=metric.name,
                    metric_value=metric.value,
                    threshold=threshold_value,
                    context=metric.tags,
                )
                self._trigger_alert(alert)
                return alert

        return None

    def _trigger_alert(self, alert: Alert):
        """Trigger an alert."""
        # Log to file
        with open(self.log_path, "a") as f:
            f.write(json.dumps(alert.to_dict()) + "\n")

        # Call registered callbacks
        for callback in self.alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                print(f"[Alert] Callback error: {e}")

    def register_callback(self, callback: Callable[[Alert], None]):
        """Register a callback for alerts."""
        self.alert_callbacks.append(callback)

    def get_recent_alerts(self, limit: int = 50) -> list[Alert]:
        """Get recent alerts."""
        if not self.log_path.exists():
            return []

        alerts = []
        with open(self.log_path, "r") as f:
            lines = f.readlines()
            for line in lines[-limit:]:
                data = json.loads(line)
                alerts.append(
                    Alert(
                        alert_id=data["alert_id"],
                        severity=AlertSeverity(data["severity"]),
                        message=data["message"],
                        metric_name=data["metric_name"],
                        metric_value=data["metric_value"],
                        threshold=data["threshold"],
                        timestamp=data["timestamp"],
                        context=data.get("context", {}),
                    )
                )

        return alerts


class AnomalyDetector:
    """Detects anomalies in metrics using statistical methods."""

    def __init__(self, log_path: Path = ANOMALIES_LOG):
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.baseline_window = 100  # Number of samples for baseline
        self.sigma_threshold = 3.0  # Standard deviations for anomaly
        self.anomaly_callbacks: list[Callable] = []

    def register_callback(self, callback: Callable):
        """Register a callback for anomaly events."""
        self.anomaly_callbacks.append(callback)

    def detect(self, metric: Metric, historical_values: list[float]) -> Optional[Anomaly]:
        """Detect if a metric value is anomalous."""
        if len(historical_values) < 10:
            return None  # Not enough data

        # Use recent history for baseline
        baseline = historical_values[-self.baseline_window :]

        if len(baseline) < 10:
            return None

        baseline_mean = mean(baseline)
        baseline_stdev = stdev(baseline) if len(baseline) > 1 else 0

        if baseline_stdev == 0:
            return None  # No variation in baseline

        # Calculate z-score
        z_score = abs((metric.value - baseline_mean) / baseline_stdev)

        if z_score >= self.sigma_threshold:
            anomaly = Anomaly(
                anomaly_id=f"ANOM-{int(time.time() * 1000)}",
                metric_name=metric.name,
                observed_value=metric.value,
                expected_range=(
                    baseline_mean - self.sigma_threshold * baseline_stdev,
                    baseline_mean + self.sigma_threshold * baseline_stdev,
                ),
                deviation_sigma=z_score,
                context=metric.tags,
            )
            self._log_anomaly(anomaly)
            return anomaly

        return None

    def _log_anomaly(self, anomaly: Anomaly):
        """Log an anomaly and fire callbacks."""
        with open(self.log_path, "a") as f:
            f.write(json.dumps(anomaly.to_dict()) + "\n")
        for cb in self.anomaly_callbacks:
            try:
                cb(anomaly)
            except Exception as e:
                print(f"[AnomalyDetector] Callback error: {e}")

    def get_recent_anomalies(self, limit: int = 50) -> list[Anomaly]:
        """Get recent anomalies."""
        if not self.log_path.exists():
            return []

        anomalies = []
        with open(self.log_path, "r") as f:
            lines = f.readlines()
            for line in lines[-limit:]:
                data = json.loads(line)
                anomalies.append(
                    Anomaly(
                        anomaly_id=data["anomaly_id"],
                        metric_name=data["metric_name"],
                        observed_value=data["observed_value"],
                        expected_range=tuple(data["expected_range"]),
                        deviation_sigma=data["deviation_sigma"],
                        timestamp=data["timestamp"],
                        context=data.get("context", {}),
                    )
                )

        return anomalies


class ControlTowerMonitor:
    """Main monitoring system for Control Tower."""

    def __init__(self):
        self.metrics = MetricsCollector()
        self.alerts = AlertManager()
        self.anomalies = AnomalyDetector()
        self._setup_default_callbacks()

    def _setup_default_callbacks(self):
        """Setup default alert callbacks."""

        def print_alert(alert: Alert):
            severity_emoji = {
                AlertSeverity.INFO: "ℹ️",
                AlertSeverity.WARNING: "⚠️",
                AlertSeverity.ERROR: "❌",
                AlertSeverity.CRITICAL: "🚨",
            }
            emoji = severity_emoji.get(alert.severity, "")
            print(f"{emoji} [{alert.severity.value.upper()}] {alert.message}")
            print(
                f"   Metric: {alert.metric_name} = {alert.metric_value:.2f} "
                f"(threshold: {alert.threshold:.2f})"
            )

        self.alerts.register_callback(print_alert)

    # Core metric recording methods

    def record_directive_issued(self, directive_id: str):
        """Record a directive being issued."""
        self.metrics.record(
            Metric(
                name="directives_issued",
                value=1,
                metric_type=MetricType.COUNTER,
                tags={"directive_id": directive_id},
            )
        )

    def record_directive_completed(self, directive_id: str, success: bool):
        """Record a directive completion."""
        self.metrics.record(
            Metric(
                name="directives_completed",
                value=1,
                metric_type=MetricType.COUNTER,
                tags={"directive_id": directive_id, "success": success},
            )
        )

        if not success:
            self.metrics.record(
                Metric(
                    name="directives_failed",
                    value=1,
                    metric_type=MetricType.COUNTER,
                    tags={"directive_id": directive_id},
                )
            )

    def record_plan_created(self, plan_id: str, iterations: int):
        """Record a plan being created."""
        metric = Metric(
            name="plan_iteration_count",
            value=iterations,
            metric_type=MetricType.HISTOGRAM,
            tags={"plan_id": plan_id},
        )
        self.metrics.record(metric)
        self.alerts.check_thresholds(metric)

    def record_plan_generation_time(self, plan_id: str, duration_ms: float):
        """Record plan generation time."""
        metric = Metric(
            name="plan_generation_time_ms",
            value=duration_ms,
            metric_type=MetricType.TIMER,
            tags={"plan_id": plan_id},
        )
        self.metrics.record(metric)
        self.alerts.check_thresholds(metric)

    def record_routing_decision(self, work_id: str, building: str, duration_ms: float):
        """Record a routing decision."""
        metric = Metric(
            name="routing_time_ms",
            value=duration_ms,
            metric_type=MetricType.TIMER,
            tags={"work_id": work_id, "building": building},
        )
        self.metrics.record(metric)
        self.alerts.check_thresholds(metric)

    def record_escalation(self, ticket_id: str, reason: str):
        """Record an escalation."""
        self.metrics.record(
            Metric(
                name="escalations",
                value=1,
                metric_type=MetricType.COUNTER,
                tags={"ticket_id": ticket_id, "reason": reason},
            )
        )

    def record_factory_execution_time(self, ticket_id: str, duration_minutes: float):
        """Record factory execution time."""
        self.metrics.record(
            Metric(
                name="factory_execution_time_minutes",
                value=duration_minutes,
                metric_type=MetricType.TIMER,
                tags={"ticket_id": ticket_id},
            )
        )

    def record_active_directives(self, count: int):
        """Record number of active directives."""
        self.metrics.record(
            Metric(
                name="active_directives",
                value=count,
                metric_type=MetricType.GAUGE,
            )
        )

    # Success metrics tracking

    def get_success_metrics(self, window_hours: int = 24) -> dict:
        """Get success metrics over a time window."""
        cutoff = datetime.now() - timedelta(hours=window_hours)

        conn = sqlite3.connect(self.metrics.db_path)
        cursor = conn.cursor()

        # Directive success rate
        cursor.execute(
            """
            SELECT tags FROM metrics
            WHERE name = 'directives_completed' AND timestamp >= ?
        """,
            (cutoff.isoformat(),),
        )

        completed = cursor.fetchall()
        total_completed = len(completed)
        successful = sum(1 for row in completed if json.loads(row[0]).get("success", False))

        success_rate = successful / total_completed if total_completed > 0 else 0

        # Escalation rate
        cursor.execute(
            """
            SELECT COUNT(*) FROM metrics
            WHERE name = 'escalations' AND timestamp >= ?
        """,
            (cutoff.isoformat(),),
        )

        escalation_count = cursor.fetchone()[0]
        escalation_rate = escalation_count / total_completed if total_completed > 0 else 0

        # Average plan iterations
        cursor.execute(
            """
            SELECT AVG(value) FROM metrics
            WHERE name = 'plan_iteration_count' AND timestamp >= ?
        """,
            (cutoff.isoformat(),),
        )

        avg_iterations = cursor.fetchone()[0] or 0

        # Average routing time
        cursor.execute(
            """
            SELECT AVG(value) FROM metrics
            WHERE name = 'routing_time_ms' AND timestamp >= ?
        """,
            (cutoff.isoformat(),),
        )

        avg_routing_time = cursor.fetchone()[0] or 0

        conn.close()

        return {
            "window_hours": window_hours,
            "total_directives": total_completed,
            "successful_directives": successful,
            "success_rate": success_rate,
            "escalation_count": escalation_count,
            "escalation_rate": escalation_rate,
            "avg_plan_iterations": avg_iterations,
            "avg_routing_time_ms": avg_routing_time,
        }

    def check_for_anomalies(self, metric_name: str):
        """Check recent metrics for anomalies."""
        recent = self.metrics.get_recent(metric_name, limit=200)
        if len(recent) < 10:
            return

        latest = recent[-1]
        historical = [m.value for m in recent[:-1]]

        anomaly = self.anomalies.detect(latest, historical)
        if anomaly:
            print(f"🔍 Anomaly detected in {metric_name}:")
            print(f"   Observed: {anomaly.observed_value:.2f}")
            print(f"   Expected: {anomaly.expected_range[0]:.2f} - {anomaly.expected_range[1]:.2f}")
            print(f"   Deviation: {anomaly.deviation_sigma:.2f}σ")

    def get_dashboard_data(self) -> dict:
        """Get data for monitoring dashboard."""
        success_metrics = self.get_success_metrics(window_hours=24)
        recent_alerts = self.alerts.get_recent_alerts(limit=10)
        recent_anomalies = self.anomalies.get_recent_anomalies(limit=10)

        return {
            "success_metrics": success_metrics,
            "recent_alerts": [alert.to_dict() for alert in recent_alerts],
            "recent_anomalies": [anomaly.to_dict() for anomaly in recent_anomalies],
            "timestamp": datetime.now().isoformat(),
        }


# Global monitor instance
_monitor = ControlTowerMonitor()


def get_monitor() -> ControlTowerMonitor:
    """Get the global monitor instance."""
    return _monitor


# =============================================================================
# Performance Profiling (merged from performance.py)
# =============================================================================

PROFILE_LOG = CONTROLTOWER_ROOT / "performance.jsonl"


@dataclass
class PerformanceMetric:
    """A single performance measurement."""

    operation: str
    duration_ms: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    context: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "operation": self.operation,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
            "context": self.context,
        }


class PerformanceProfiler:
    """Collects and analyzes performance metrics."""

    def __init__(self):
        self.metrics: list[PerformanceMetric] = []
        self.operation_stats: dict[str, list[float]] = defaultdict(list)
        PROFILE_LOG.parent.mkdir(parents=True, exist_ok=True)

    def record(self, operation: str, duration_ms: float, context: Optional[dict] = None):
        """Record a performance metric."""
        metric = PerformanceMetric(
            operation=operation,
            duration_ms=duration_ms,
            context=context or {},
        )

        self.metrics.append(metric)
        self.operation_stats[operation].append(duration_ms)

        # Write to log file
        with open(PROFILE_LOG, "a") as f:
            f.write(json.dumps(metric.to_dict()) + "\n")

    def get_stats(self, operation: Optional[str] = None) -> dict:
        """Get statistics for operations."""
        if operation:
            durations = self.operation_stats.get(operation, [])
            if not durations:
                return {}

            return {
                "operation": operation,
                "count": len(durations),
                "min_ms": min(durations),
                "max_ms": max(durations),
                "avg_ms": sum(durations) / len(durations),
                "total_ms": sum(durations),
            }

        # Return stats for all operations
        stats = {}
        for op, durations in self.operation_stats.items():
            stats[op] = {
                "count": len(durations),
                "min_ms": min(durations),
                "max_ms": max(durations),
                "avg_ms": sum(durations) / len(durations),
                "total_ms": sum(durations),
            }

        return stats

    def get_hot_paths(self, top_n: int = 10) -> list[tuple[str, dict]]:
        """Get the top N operations by total time."""
        stats = self.get_stats()
        sorted_ops = sorted(stats.items(), key=lambda x: x[1]["total_ms"], reverse=True)
        return sorted_ops[:top_n]

    def clear(self):
        """Clear collected metrics."""
        self.metrics.clear()
        self.operation_stats.clear()


# Global profiler instance
_profiler = PerformanceProfiler()


def get_profiler() -> PerformanceProfiler:
    """Get the global profiler instance."""
    return _profiler


import functools
from contextlib import contextmanager


@contextmanager
def profile(operation: str, context: Optional[dict] = None):
    """
    Context manager for profiling a code block.

    Usage:
        with profile("route_work"):
            result = router.route_work(description)
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        _profiler.record(operation, duration_ms, context)


def profile_function(operation: Optional[str] = None):
    """
    Decorator for profiling a function.

    Usage:
        @profile_function("route_work")
        def route_work(self, description):
            ...
    """

    def decorator(func: Callable) -> Callable:
        op_name = operation or f"{func.__module__}.{func.__name__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with profile(op_name):
                return func(*args, **kwargs)

        return wrapper

    return decorator


def optimize_hot_path(threshold_ms: float = 100):
    """
    Decorator that logs a warning if a function exceeds a time threshold.

    Usage:
        @optimize_hot_path(threshold_ms=50)
        def slow_function():
            ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = func(*args, **kwargs)
            duration_ms = (time.perf_counter() - start) * 1000

            if duration_ms > threshold_ms:
                print(
                    f"[Performance] {func.__name__} took {duration_ms:.2f}ms "
                    f"(threshold: {threshold_ms}ms)"
                )

            return result

        return wrapper

    return decorator


# =============================================================================
# CLI
# =============================================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Control Tower Monitoring")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # metrics command
    metrics_parser = subparsers.add_parser("metrics", help="Show metrics")
    metrics_parser.add_argument("--name", "-n", help="Metric name")
    metrics_parser.add_argument(
        "--window", "-w", type=int, default=60, help="Time window (minutes)"
    )

    # alerts command
    alerts_parser = subparsers.add_parser("alerts", help="Show recent alerts")
    alerts_parser.add_argument("--limit", "-l", type=int, default=20, help="Number of alerts")

    # anomalies command
    anomalies_parser = subparsers.add_parser("anomalies", help="Show recent anomalies")
    anomalies_parser.add_argument("--limit", "-l", type=int, default=20, help="Number of anomalies")

    # dashboard command
    subparsers.add_parser("dashboard", help="Show monitoring dashboard")

    # success command
    success_parser = subparsers.add_parser("success", help="Show success metrics")
    success_parser.add_argument("--hours", type=int, default=24, help="Time window (hours)")

    args = parser.parse_args()
    monitor = get_monitor()

    if args.command == "metrics":
        if args.name:
            stats = monitor.metrics.get_stats(args.name, window_minutes=args.window)
            if stats:
                print(f"Metrics for {args.name} (last {args.window} minutes):")
                print(f"  Count: {stats['count']}")
                print(f"  Min: {stats['min']:.2f}")
                print(f"  Max: {stats['max']:.2f}")
                print(f"  Mean: {stats['mean']:.2f}")
                print(f"  StdDev: {stats['stdev']:.2f}")
            else:
                print(f"No data for metric: {args.name}")
        else:
            print("Please specify a metric name with --name")

    elif args.command == "alerts":
        alerts = monitor.alerts.get_recent_alerts(limit=args.limit)
        if alerts:
            print(f"Recent Alerts ({len(alerts)}):")
            print("-" * 80)
            for alert in alerts:
                print(f"[{alert.severity.value.upper()}] {alert.message}")
                print(f"  Time: {alert.timestamp}")
                print(
                    f"  Metric: {alert.metric_name} = {alert.metric_value:.2f} "
                    f"(threshold: {alert.threshold:.2f})"
                )
                print()
        else:
            print("No alerts found")

    elif args.command == "anomalies":
        anomalies = monitor.anomalies.get_recent_anomalies(limit=args.limit)
        if anomalies:
            print(f"Recent Anomalies ({len(anomalies)}):")
            print("-" * 80)
            for anomaly in anomalies:
                print(f"Anomaly in {anomaly.metric_name}")
                print(f"  Time: {anomaly.timestamp}")
                print(f"  Observed: {anomaly.observed_value:.2f}")
                print(
                    f"  Expected: {anomaly.expected_range[0]:.2f} - {anomaly.expected_range[1]:.2f}"
                )
                print(f"  Deviation: {anomaly.deviation_sigma:.2f}σ")
                print()
        else:
            print("No anomalies detected")

    elif args.command == "dashboard":
        data = monitor.get_dashboard_data()
        print("=" * 80)
        print("CONTROL TOWER MONITORING DASHBOARD")
        print("=" * 80)
        print()

        metrics = data["success_metrics"]
        print("Success Metrics (24h):")
        print(f"  Total Directives: {metrics['total_directives']}")
        print(f"  Success Rate: {metrics['success_rate']:.1%}")
        print(f"  Escalation Rate: {metrics['escalation_rate']:.1%}")
        print(f"  Avg Plan Iterations: {metrics['avg_plan_iterations']:.1f}")
        print(f"  Avg Routing Time: {metrics['avg_routing_time_ms']:.0f}ms")
        print()

        if data["recent_alerts"]:
            print(f"Recent Alerts ({len(data['recent_alerts'])}):")
            for alert in data["recent_alerts"][:5]:
                print(f"  [{alert['severity'].upper()}] {alert['message']}")
            print()

        if data["recent_anomalies"]:
            print(f"Recent Anomalies ({len(data['recent_anomalies'])}):")
            for anomaly in data["recent_anomalies"][:5]:
                print(
                    f"  {anomaly['metric_name']}: {anomaly['observed_value']:.2f} "
                    f"({anomaly['deviation_sigma']:.1f}σ)"
                )
            print()

        print(f"Last Updated: {data['timestamp']}")

    elif args.command == "success":
        metrics = monitor.get_success_metrics(window_hours=args.hours)
        print(f"Success Metrics (last {args.hours} hours):")
        print("-" * 60)
        print(f"Total Directives: {metrics['total_directives']}")
        print(f"Successful: {metrics['successful_directives']}")
        print(f"Success Rate: {metrics['success_rate']:.1%}")
        print(f"Escalations: {metrics['escalation_count']}")
        print(f"Escalation Rate: {metrics['escalation_rate']:.1%}")
        print(f"Avg Plan Iterations: {metrics['avg_plan_iterations']:.2f}")
        print(f"Avg Routing Time: {metrics['avg_routing_time_ms']:.2f}ms")
