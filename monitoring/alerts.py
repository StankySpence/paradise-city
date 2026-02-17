#!/usr/bin/env python3
"""
Paradise City Alerts - Alert Management & Escalation System

Manages alert thresholds, escalation rules, and notification history.
Integrates with Telegram notifications.

Features:
- Configurable alert thresholds
- Escalation: warning → critical → emergency
- Alert acknowledgment and history
- Alert correlation and grouping
- Notification cooldowns to prevent spam

Usage:
    from monitoring.alerts import AlertManager, AlertSeverity
    
    manager = AlertManager()
    manager.trigger_alert(
        severity=AlertSeverity.WARNING,
        title="High CPU Usage",
        message="CPU usage above 80%",
        source="health_daemon"
    )
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from pathlib import Path
from typing import Any, Optional, Callable
from collections import defaultdict
import threading

# Data storage path
DATA_DIR = Path.home() / ".autonomous" / "paradise-city" / "alerts"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"
    
    def __lt__(self, other):
        order = [AlertSeverity.INFO, AlertSeverity.WARNING, AlertSeverity.CRITICAL, AlertSeverity.EMERGENCY]
        return order.index(self) < order.index(other)
    
    def __le__(self, other):
        return self == other or self < other
    
    def __gt__(self, other):
        return not self <= other
    
    def __ge__(self, other):
        return not self < other


class AlertStatus(Enum):
    """Alert lifecycle status."""
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    SUPPRESSED = "suppressed"


class EscalationLevel(Enum):
    """Escalation stages."""
    L1 = "level_1"      # Initial alert
    L2 = "level_2"      # Escalated (warning → critical)
    L3 = "level_3"      # Emergency escalation
    RESOLVED = "resolved"


@dataclass
class AlertThreshold:
    """Configurable threshold for alert triggering."""
    name: str
    warning_value: float
    critical_value: float
    emergency_value: float
    unit: str = ""
    duration_seconds: int = 0  # How long condition must persist
    cooldown_seconds: int = 300  # Minimum time between alerts
    
    def check(self, value: float) -> tuple[AlertSeverity, bool]:
        """
        Check if value exceeds any threshold.
        Returns (severity, triggered).
        """
        if value >= self.emergency_value:
            return AlertSeverity.EMERGENCY, True
        elif value >= self.critical_value:
            return AlertSeverity.CRITICAL, True
        elif value >= self.warning_value:
            return AlertSeverity.WARNING, True
        return AlertSeverity.INFO, False


@dataclass
class Alert:
    """Represents a single alert."""
    id: str
    severity: AlertSeverity
    status: AlertStatus
    title: str
    message: str
    source: str
    building: Optional[str]
    created_at: datetime
    updated_at: datetime
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    escalation_level: EscalationLevel = EscalationLevel.L1
    escalation_history: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    notification_count: int = 0
    last_notification_at: Optional[datetime] = None
    correlation_id: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "severity": self.severity.value,
            "status": self.status.value,
            "title": self.title,
            "message": self.message,
            "source": self.source,
            "building": self.building,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            "acknowledged_by": self.acknowledged_by,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "escalation_level": self.escalation_level.value,
            "escalation_history": self.escalation_history,
            "metadata": self.metadata,
            "notification_count": self.notification_count,
            "last_notification_at": self.last_notification_at.isoformat() if self.last_notification_at else None,
            "correlation_id": self.correlation_id,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> Alert:
        return cls(
            id=data["id"],
            severity=AlertSeverity(data["severity"]),
            status=AlertStatus(data["status"]),
            title=data["title"],
            message=data["message"],
            source=data["source"],
            building=data.get("building"),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            acknowledged_at=datetime.fromisoformat(data["acknowledged_at"]) if data.get("acknowledged_at") else None,
            acknowledged_by=data.get("acknowledged_by"),
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            escalation_level=EscalationLevel(data.get("escalation_level", "level_1")),
            escalation_history=data.get("escalation_history", []),
            metadata=data.get("metadata", {}),
            notification_count=data.get("notification_count", 0),
            last_notification_at=datetime.fromisoformat(data["last_notification_at"]) if data.get("last_notification_at") else None,
            correlation_id=data.get("correlation_id"),
        )
    
    @property
    def age_seconds(self) -> float:
        """Get age of alert in seconds."""
        return (datetime.now() - self.created_at).total_seconds()
    
    @property
    def is_escalated(self) -> bool:
        """Check if alert has been escalated."""
        return self.escalation_level != EscalationLevel.L1


@dataclass
class EscalationRule:
    """Rule for escalating alerts."""
    name: str
    from_severity: AlertSeverity
    to_severity: AlertSeverity
    after_minutes: int
    condition: str = "age"  # age, recurrence, manual
    
    def should_escalate(self, alert: Alert) -> bool:
        """Check if alert should be escalated."""
        if alert.severity != self.from_severity:
            return False
        if alert.status != AlertStatus.ACTIVE:
            return False
        
        age_minutes = alert.age_seconds / 60
        return age_minutes >= self.after_minutes


class AlertStore:
    """Persistent storage for alerts."""
    
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.alerts_file = data_dir / "alerts.jsonl"
        self.index_file = data_dir / "alert_index.json"
    
    def save_alert(self, alert: Alert):
        """Append alert to storage."""
        with open(self.alerts_file, 'a') as f:
            f.write(json.dumps(alert.to_dict()) + '\n')
    
    def update_alert(self, alert: Alert):
        """Update existing alert in storage."""
        # Read all alerts
        alerts = self.load_all_alerts()
        
        # Find and update
        for i, a in enumerate(alerts):
            if a.id == alert.id:
                alerts[i] = alert
                break
        
        # Write back
        with open(self.alerts_file, 'w') as f:
            for a in alerts:
                f.write(json.dumps(a.to_dict()) + '\n')
    
    def load_all_alerts(self) -> list[Alert]:
        """Load all alerts from storage."""
        alerts = []
        if not self.alerts_file.exists():
            return alerts
        
        with open(self.alerts_file) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    alerts.append(Alert.from_dict(data))
                except Exception as e:
                    print(f"Error loading alert: {e}")
        
        return alerts
    
    def load_recent_alerts(self, hours: int = 24) -> list[Alert]:
        """Load alerts from recent hours."""
        cutoff = datetime.now() - timedelta(hours=hours)
        all_alerts = self.load_all_alerts()
        return [a for a in all_alerts if a.created_at >= cutoff]
    
    def get_active_alerts(self) -> list[Alert]:
        """Get all active (non-resolved) alerts."""
        return [
            a for a in self.load_all_alerts()
            if a.status in [AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED]
        ]


class AlertManager:
    """
    Central alert management for Paradise City.
    
    Features:
    - Threshold-based alert triggering
    - Automatic escalation (warning → critical → emergency)
    - Alert acknowledgment and resolution
    - Telegram notifications
    - Alert correlation and grouping
    - Cooldown management to prevent spam
    """
    
    # Default thresholds
    DEFAULT_THRESHOLDS = {
        "cpu_percent": AlertThreshold("cpu_percent", 70, 85, 95, "%"),
        "memory_percent": AlertThreshold("memory_percent", 80, 90, 95, "%"),
        "disk_percent": AlertThreshold("disk_percent", 80, 90, 95, "%"),
        "response_time_ms": AlertThreshold("response_time_ms", 500, 2000, 5000, "ms"),
        "error_rate": AlertThreshold("error_rate", 5, 15, 30, "%"),
        "building_health": AlertThreshold("building_health", 70, 50, 30, "%", cooldown_seconds=600),
    }
    
    # Default escalation rules
    DEFAULT_ESCALATION_RULES = [
        EscalationRule("warning_to_critical", AlertSeverity.WARNING, AlertSeverity.CRITICAL, 30),
        EscalationRule("critical_to_emergency", AlertSeverity.CRITICAL, AlertSeverity.EMERGENCY, 15),
    ]
    
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir
        self.store = AlertStore(data_dir)
        self.thresholds: dict[str, AlertThreshold] = dict(self.DEFAULT_THRESHOLDS)
        self.escalation_rules: list[EscalationRule] = list(self.DEFAULT_ESCALATION_RULES)
        
        self._lock = threading.RLock()
        self._cooldowns: dict[str, datetime] = {}
        self._notification_callbacks: list[Callable[[Alert], None]] = []
        
        # Try to initialize notification center
        try:
            import sys
            sys.path.insert(0, str(Path.home() / "DEV" / "paradise-city"))
            from notifications import NotificationCenter, AlertSeverity as NotifSeverity
            self.notification_center = NotificationCenter()
            self._notif_severity_map = {
                AlertSeverity.INFO: NotifSeverity.INFO,
                AlertSeverity.WARNING: NotifSeverity.WARNING,
                AlertSeverity.CRITICAL: NotifSeverity.ERROR,
                AlertSeverity.EMERGENCY: NotifSeverity.CRITICAL,
            }
            self.notifications_enabled = True
        except Exception as e:
            self.notification_center = None
            self.notifications_enabled = False
            print(f"Notifications not available: {e}")
        
        # Load thresholds from config if exists
        self._load_config()
        
        # Start escalation watcher
        self._escalation_thread = threading.Thread(target=self._escalation_watcher, daemon=True)
        self._escalation_thread.start()
    
    def _load_config(self):
        """Load configuration from file."""
        config_file = self.data_dir / "config.json"
        if config_file.exists():
            try:
                with open(config_file) as f:
                    config = json.load(f)
                    # Load custom thresholds
                    for name, thresh_data in config.get("thresholds", {}).items():
                        self.thresholds[name] = AlertThreshold(**thresh_data)
            except Exception as e:
                print(f"Error loading config: {e}")
    
    def _save_config(self):
        """Save configuration to file."""
        config_file = self.data_dir / "config.json"
        try:
            config = {
                "thresholds": {
                    name: {
                        "name": t.name,
                        "warning_value": t.warning_value,
                        "critical_value": t.critical_value,
                        "emergency_value": t.emergency_value,
                        "unit": t.unit,
                        "duration_seconds": t.duration_seconds,
                        "cooldown_seconds": t.cooldown_seconds,
                    }
                    for name, t in self.thresholds.items()
                }
            }
            with open(config_file, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")
    
    def _escalation_watcher(self):
        """Background thread to watch for escalations."""
        while True:
            time.sleep(60)  # Check every minute
            try:
                self._process_escalations()
            except Exception as e:
                print(f"Error in escalation watcher: {e}")
    
    def _process_escalations(self):
        """Process pending escalations."""
        with self._lock:
            active_alerts = self.store.get_active_alerts()
            
            for alert in active_alerts:
                for rule in self.escalation_rules:
                    if rule.should_escalate(alert):
                        self._escalate_alert(alert, rule)
    
    def _escalate_alert(self, alert: Alert, rule: EscalationRule):
        """Escalate an alert to a higher severity."""
        old_severity = alert.severity
        
        # Determine new escalation level
        if alert.escalation_level == EscalationLevel.L1:
            alert.escalation_level = EscalationLevel.L2
        elif alert.escalation_level == EscalationLevel.L2:
            alert.escalation_level = EscalationLevel.L3
        
        # Update severity
        alert.severity = rule.to_severity
        alert.updated_at = datetime.now()
        
        # Record escalation
        alert.escalation_history.append({
            "from_severity": old_severity.value,
            "to_severity": alert.severity.value,
            "timestamp": datetime.now().isoformat(),
            "rule": rule.name,
        })
        
        # Update message
        alert.message = f"[ESCALATED from {old_severity.value}] {alert.message}"
        
        # Save and notify
        self.store.update_alert(alert)
        self._notify(alert)
    
    def _is_on_cooldown(self, key: str, cooldown_seconds: int = 300) -> bool:
        """Check if alert type is on cooldown."""
        if key not in self._cooldowns:
            return False
        return datetime.now() < self._cooldowns[key]
    
    def _set_cooldown(self, key: str, cooldown_seconds: int = 300):
        """Set cooldown for an alert type."""
        self._cooldowns[key] = datetime.now() + timedelta(seconds=cooldown_seconds)
    
    def _notify(self, alert: Alert):
        """Send notification for an alert."""
        alert.notification_count += 1
        alert.last_notification_at = datetime.now()
        
        # Telegram notification
        if self.notifications_enabled and self.notification_center:
            try:
                notif_severity = self._notif_severity_map.get(alert.severity)
                self.notification_center.send_alert(
                    title=f"🚨 {alert.title}",
                    message=alert.message,
                    severity=notif_severity,
                    source=alert.source,
                    building=alert.building,
                    metadata={
                        "alert_id": alert.id,
                        "escalation_level": alert.escalation_level.value,
                    }
                )
            except Exception as e:
                print(f"Failed to send notification: {e}")
        
        # Trigger callbacks
        for callback in self._notification_callbacks:
            try:
                callback(alert)
            except Exception as e:
                print(f"Callback error: {e}")
    
    def trigger_alert(
        self,
        severity: AlertSeverity,
        title: str,
        message: str,
        source: str,
        building: Optional[str] = None,
        metadata: dict = None,
        correlation_id: Optional[str] = None,
    ) -> Alert:
        """
        Manually trigger an alert.
        
        Args:
            severity: Alert severity level
            title: Short alert title
            message: Detailed alert message
            source: Component that generated the alert
            building: Related building (if any)
            metadata: Additional structured data
            correlation_id: ID to group related alerts
        
        Returns:
            The created Alert object
        """
        cooldown_key = f"{source}:{building}:{title}"
        
        with self._lock:
            # Check cooldown
            if severity in [AlertSeverity.WARNING, AlertSeverity.INFO]:
                if self._is_on_cooldown(cooldown_key):
                    return None
                self._set_cooldown(cooldown_key)
            
            # Create alert
            alert = Alert(
                id=str(uuid.uuid4())[:12],
                severity=severity,
                status=AlertStatus.ACTIVE,
                title=title,
                message=message,
                source=source,
                building=building,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                metadata=metadata or {},
                correlation_id=correlation_id or str(uuid.uuid4())[:8],
            )
            
            # Save
            self.store.save_alert(alert)
            
            # Notify
            self._notify(alert)
            
            return alert
    
    def check_threshold(
        self,
        threshold_name: str,
        value: float,
        source: str,
        building: Optional[str] = None,
        message_template: str = None,
    ) -> Optional[Alert]:
        """
        Check a value against a threshold and trigger alert if exceeded.
        
        Args:
            threshold_name: Name of the threshold to check
            value: Current value
            source: Component reporting the value
            building: Related building (if any)
            message_template: Custom message template
        
        Returns:
            Alert if triggered, None otherwise
        """
        threshold = self.thresholds.get(threshold_name)
        if not threshold:
            return None
        
        severity, triggered = threshold.check(value)
        if not triggered:
            return None
        
        # Check cooldown
        cooldown_key = f"threshold:{threshold_name}:{building or 'system'}"
        if self._is_on_cooldown(cooldown_key, threshold.cooldown_seconds):
            return None
        
        self._set_cooldown(cooldown_key, threshold.cooldown_seconds)
        
        # Build message
        if message_template:
            message = message_template.format(
                value=value,
                unit=threshold.unit,
                threshold=threshold.warning_value,
            )
        else:
            message = f"{threshold_name} is {value}{threshold.unit} (threshold: {threshold.warning_value}{threshold.unit})"
        
        return self.trigger_alert(
            severity=severity,
            title=f"{threshold_name.replace('_', ' ').title()} Alert",
            message=message,
            source=source,
            building=building,
            metadata={
                "threshold_name": threshold_name,
                "value": value,
                "threshold": threshold.warning_value,
            }
        )
    
    def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str = "system",
    ) -> bool:
        """
        Acknowledge an alert.
        
        Args:
            alert_id: ID of the alert to acknowledge
            acknowledged_by: User/system acknowledging
        
        Returns:
            True if alert was found and acknowledged
        """
        with self._lock:
            alerts = self.store.load_all_alerts()
            for alert in alerts:
                if alert.id == alert_id:
                    alert.status = AlertStatus.ACKNOWLEDGED
                    alert.acknowledged_at = datetime.now()
                    alert.acknowledged_by = acknowledged_by
                    alert.updated_at = datetime.now()
                    self.store.update_alert(alert)
                    return True
            return False
    
    def resolve_alert(
        self,
        alert_id: str,
        resolution_note: str = None,
    ) -> bool:
        """
        Mark an alert as resolved.
        
        Args:
            alert_id: ID of the alert to resolve
            resolution_note: Optional note about the resolution
        
        Returns:
            True if alert was found and resolved
        """
        with self._lock:
            alerts = self.store.load_all_alerts()
            for alert in alerts:
                if alert.id == alert_id:
                    alert.status = AlertStatus.RESOLVED
                    alert.resolved_at = datetime.now()
                    alert.updated_at = datetime.now()
                    if resolution_note:
                        alert.metadata["resolution_note"] = resolution_note
                    self.store.update_alert(alert)
                    return True
            return False
    
    def resolve_by_correlation(
        self,
        correlation_id: str,
        resolution_note: str = None,
    ) -> int:
        """
        Resolve all alerts with a given correlation ID.
        
        Returns:
            Number of alerts resolved
        """
        with self._lock:
            alerts = self.store.load_all_alerts()
            resolved_count = 0
            
            for alert in alerts:
                if alert.correlation_id == correlation_id and alert.status != AlertStatus.RESOLVED:
                    alert.status = AlertStatus.RESOLVED
                    alert.resolved_at = datetime.now()
                    alert.updated_at = datetime.now()
                    if resolution_note:
                        alert.metadata["resolution_note"] = resolution_note
                    self.store.update_alert(alert)
                    resolved_count += 1
            
            return resolved_count
    
    def get_active_alerts(
        self,
        severity: AlertSeverity = None,
        building: str = None,
        source: str = None,
    ) -> list[Alert]:
        """Get active alerts with optional filtering."""
        alerts = self.store.get_active_alerts()
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        if building:
            alerts = [a for a in alerts if a.building == building]
        if source:
            alerts = [a for a in alerts if a.source == source]
        
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)
    
    def get_alert_history(
        self,
        hours: int = 24,
        severity: AlertSeverity = None,
    ) -> list[Alert]:
        """Get alert history."""
        alerts = self.store.load_recent_alerts(hours)
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)
    
    def get_alert_stats(self, hours: int = 24) -> dict:
        """Get alert statistics."""
        alerts = self.store.load_recent_alerts(hours)
        
        by_severity = defaultdict(int)
        by_status = defaultdict(int)
        by_source = defaultdict(int)
        
        for alert in alerts:
            by_severity[alert.severity.value] += 1
            by_status[alert.status.value] += 1
            by_source[alert.source] += 1
        
        return {
            "period_hours": hours,
            "total_alerts": len(alerts),
            "active_alerts": sum(1 for a in alerts if a.status == AlertStatus.ACTIVE),
            "acknowledged_alerts": sum(1 for a in alerts if a.status == AlertStatus.ACKNOWLEDGED),
            "resolved_alerts": sum(1 for a in alerts if a.status == AlertStatus.RESOLVED),
            "by_severity": dict(by_severity),
            "by_status": dict(by_status),
            "by_source": dict(by_source),
            "avg_resolution_minutes": self._avg_resolution_time(alerts),
        }
    
    def _avg_resolution_time(self, alerts: list[Alert]) -> Optional[float]:
        """Calculate average resolution time in minutes."""
        resolved = [a for a in alerts if a.resolved_at and a.created_at]
        if not resolved:
            return None
        
        total_seconds = sum(
            (a.resolved_at - a.created_at).total_seconds()
            for a in resolved
        )
        return round(total_seconds / len(resolved) / 60, 2)
    
    def register_notification_callback(self, callback: Callable[[Alert], None]):
        """Register a callback for alert notifications."""
        self._notification_callbacks.append(callback)
    
    def set_threshold(
        self,
        name: str,
        warning: float,
        critical: float,
        emergency: float,
        unit: str = "",
    ):
        """Set or update a threshold."""
        self.thresholds[name] = AlertThreshold(
            name=name,
            warning_value=warning,
            critical_value=critical,
            emergency_value=emergency,
            unit=unit,
        )
        self._save_config()
    
    def suppress_alert(self, alert_id: str, reason: str = None) -> bool:
        """Suppress an alert (hide from active list but keep record)."""
        with self._lock:
            alerts = self.store.load_all_alerts()
            for alert in alerts:
                if alert.id == alert_id:
                    alert.status = AlertStatus.SUPPRESSED
                    alert.updated_at = datetime.now()
                    if reason:
                        alert.metadata["suppression_reason"] = reason
                    self.store.update_alert(alert)
                    return True
            return False


# Singleton instance
_alert_manager: Optional[AlertManager] = None


def get_alert_manager() -> AlertManager:
    """Get the singleton alert manager instance."""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager


if __name__ == "__main__":
    # Test the alert manager
    manager = AlertManager()
    
    # Trigger some test alerts
    alert1 = manager.trigger_alert(
        severity=AlertSeverity.WARNING,
        title="Test Warning",
        message="This is a test warning alert",
        source="test",
    )
    print(f"Created alert: {alert1.id}")
    
    alert2 = manager.trigger_alert(
        severity=AlertSeverity.CRITICAL,
        title="Test Critical",
        message="This is a test critical alert",
        source="test",
        building="controltower",
    )
    print(f"Created alert: {alert2.id}")
    
    # Check threshold
    alert3 = manager.check_threshold("cpu_percent", 75.0, "test")
    print(f"Threshold alert: {alert3.id if alert3 else 'None'}")
    
    # Get stats
    stats = manager.get_alert_stats()
    print(f"\nAlert stats: {json.dumps(stats, indent=2)}")
    
    # Get active alerts
    active = manager.get_active_alerts()
    print(f"\nActive alerts: {len(active)}")
    for a in active:
        print(f"  - [{a.severity.value}] {a.title}: {a.message[:50]}...")
