#!/usr/bin/env python3
"""
Notification History - Log and query past notifications.

Provides persistence and retrieval of notification history.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterator, Optional

from .center import AlertSeverity, Notification, NotificationType

logger = logging.getLogger("paradise.notifications.history")


@dataclass
class NotificationEntry:
    """A notification entry in the history log."""
    notification: Notification
    delivered_channels: list[str] = field(default_factory=list)
    failed_channels: list[str] = field(default_factory=list)
    delivery_time_ms: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "notification": self.notification.to_dict(),
            "delivered_channels": self.delivered_channels,
            "failed_channels": self.failed_channels,
            "delivery_time_ms": self.delivery_time_ms,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> NotificationEntry:
        """Create from dictionary."""
        return cls(
            notification=Notification.from_dict(data["notification"]),
            delivered_channels=data.get("delivered_channels", []),
            failed_channels=data.get("failed_channels", []),
            delivery_time_ms=data.get("delivery_time_ms", 0.0),
        )


class NotificationHistory:
    """
    Manages notification history with persistence.
    
    Stores notifications in JSONL format for easy appending and reading.
    """
    
    def __init__(self, history_file: Optional[Path] = None, max_entries: int = 10000):
        self.history_file = history_file or Path.home() / ".paradise-city" / "notifications" / "history.jsonl"
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        self.max_entries = max_entries
        self.logger = logging.getLogger("paradise.notifications.history")
    
    def add(self, notification: Notification) -> NotificationEntry:
        """Add a notification to history."""
        entry = NotificationEntry(notification=notification)
        
        try:
            with open(self.history_file, "a") as f:
                f.write(json.dumps(entry.to_dict()) + "\n")
            
            self.logger.debug(f"Added notification {notification.id} to history")
            
            # Check if we need to rotate
            self._maybe_rotate()
            
        except Exception as e:
            self.logger.error(f"Failed to add to history: {e}")
        
        return entry
    
    def update_delivery(
        self,
        notification_id: str,
        delivered_channels: list[str],
        failed_channels: list[str],
        delivery_time_ms: float,
    ) -> None:
        """Update delivery status (called after sending)."""
        # In JSONL we can't easily update in place, so we rewrite the file
        # This is a simple implementation - for high volume, use a proper database
        try:
            entries = list(self._read_all())
            
            for entry in entries:
                if entry.notification.id == notification_id:
                    entry.delivered_channels = delivered_channels
                    entry.failed_channels = failed_channels
                    entry.delivery_time_ms = delivery_time_ms
                    break
            
            # Rewrite file
            with open(self.history_file, "w") as f:
                for entry in entries[-self.max_entries:]:  # Keep only recent
                    f.write(json.dumps(entry.to_dict()) + "\n")
                    
        except Exception as e:
            self.logger.error(f"Failed to update delivery: {e}")
    
    def get_recent(
        self,
        limit: int = 100,
        severity: Optional[AlertSeverity] = None,
        notification_type: Optional[NotificationType] = None,
        building: Optional[str] = None,
    ) -> list[NotificationEntry]:
        """Get recent notifications with optional filtering."""
        entries = []
        
        for entry in self._read_all():
            # Apply filters
            if severity and entry.notification.severity != severity:
                continue
            if notification_type and entry.notification.notification_type != notification_type:
                continue
            if building and entry.notification.building != building:
                continue
            
            entries.append(entry)
            
            if len(entries) >= limit:
                break
        
        return entries
    
    def get_by_time_range(
        self,
        start: datetime,
        end: datetime,
        severity: Optional[AlertSeverity] = None,
    ) -> list[NotificationEntry]:
        """Get notifications within a time range."""
        entries = []
        
        for entry in self._read_all():
            ts = entry.notification.timestamp
            if start <= ts <= end:
                if severity and entry.notification.severity != severity:
                    continue
                entries.append(entry)
        
        return entries
    
    def get_by_id(self, notification_id: str) -> Optional[NotificationEntry]:
        """Get a specific notification by ID."""
        for entry in self._read_all():
            if entry.notification.id == notification_id:
                return entry
        return None
    
    def search(self, query: str, limit: int = 100) -> list[NotificationEntry]:
        """Search notifications by text content."""
        entries = []
        query_lower = query.lower()
        
        for entry in self._read_all():
            notification = entry.notification
            if (
                query_lower in notification.title.lower() or
                query_lower in notification.message.lower() or
                query_lower in (notification.building or "").lower()
            ):
                entries.append(entry)
                
                if len(entries) >= limit:
                    break
        
        return entries
    
    def get_stats(self, days: int = 7) -> dict:
        """Get notification statistics."""
        since = datetime.now() - timedelta(days=days)
        
        stats = {
            "total": 0,
            "by_severity": {},
            "by_type": {},
            "by_building": {},
            "delivery_success_rate": 0.0,
        }
        
        total_delivered = 0
        total_attempted = 0
        
        for entry in self._read_all():
            if entry.notification.timestamp < since:
                continue
            
            stats["total"] += 1
            
            # Severity
            sev = entry.notification.severity.value
            stats["by_severity"][sev] = stats["by_severity"].get(sev, 0) + 1
            
            # Type
            typ = entry.notification.notification_type.value
            stats["by_type"][typ] = stats["by_type"].get(typ, 0) + 1
            
            # Building
            bld = entry.notification.building or "unknown"
            stats["by_building"][bld] = stats["by_building"].get(bld, 0) + 1
            
            # Delivery
            total_delivered += len(entry.delivered_channels)
            total_attempted += len(entry.delivered_channels) + len(entry.failed_channels)
        
        if total_attempted > 0:
            stats["delivery_success_rate"] = total_delivered / total_attempted
        
        return stats
    
    def clear(self, older_than_days: Optional[int] = None) -> int:
        """
        Clear notification history.
        
        Args:
            older_than_days: If set, only clear entries older than this many days
        
        Returns:
            Number of entries removed
        """
        if older_than_days:
            cutoff = datetime.now() - timedelta(days=older_than_days)
            entries = [e for e in self._read_all() if e.notification.timestamp >= cutoff]
            removed = sum(1 for e in self._read_all() if e.notification.timestamp < cutoff)
        else:
            entries = []
            removed = sum(1 for _ in self._read_all())
        
        try:
            with open(self.history_file, "w") as f:
                for entry in entries:
                    f.write(json.dumps(entry.to_dict()) + "\n")
            
            self.logger.info(f"Cleared {removed} notifications from history")
            return removed
            
        except Exception as e:
            self.logger.error(f"Failed to clear history: {e}")
            return 0
    
    def _read_all(self) -> Iterator[NotificationEntry]:
        """Read all entries from history file."""
        if not self.history_file.exists():
            return
        
        try:
            with open(self.history_file) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            data = json.loads(line)
                            yield NotificationEntry.from_dict(data)
                        except (json.JSONDecodeError, KeyError) as e:
                            self.logger.warning(f"Skipping invalid history entry: {e}")
                            continue
        except Exception as e:
            self.logger.error(f"Failed to read history: {e}")
    
    def _maybe_rotate(self) -> None:
        """Rotate history file if it gets too large."""
        try:
            line_count = sum(1 for _ in self._read_all())
            
            if line_count > self.max_entries * 1.5:  # Rotate at 150% capacity
                self.logger.info(f"Rotating history file (entries: {line_count})")
                entries = list(self._read_all())
                
                # Keep only the most recent entries
                with open(self.history_file, "w") as f:
                    for entry in entries[-self.max_entries:]:
                        f.write(json.dumps(entry.to_dict()) + "\n")
                
                self.logger.info(f"Rotated history, kept {self.max_entries} entries")
                
        except Exception as e:
            self.logger.error(f"Failed to rotate history: {e}")
    
    def export(self, export_path: Path, format: str = "json") -> None:
        """Export history to file."""
        entries = list(self._read_all())
        
        if format == "json":
            with open(export_path, "w") as f:
                json.dump([e.to_dict() for e in entries], f, indent=2)
        
        elif format == "csv":
            import csv
            with open(export_path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["id", "timestamp", "severity", "type", "building", "title", "message"])
                for entry in entries:
                    n = entry.notification
                    writer.writerow([
                        n.id,
                        n.timestamp.isoformat(),
                        n.severity.value,
                        n.notification_type.value,
                        n.building or "",
                        n.title,
                        n.message,
                    ])
        
        self.logger.info(f"Exported {len(entries)} notifications to {export_path}")
