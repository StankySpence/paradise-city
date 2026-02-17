"""Audit trail module for Locksmith credential access tracking.

This module provides Python bindings for the Locksmith audit system.
Logs all credential access to an append-only JSONL file for security auditing.

The Locksmith core is implemented in Rust (see src/audit/mod.rs), but this
Python module provides a compatible interface for Paradise City's Python
components. Both implementations write to the same JSONL format and can
read each other's log entries.

Default log location: ~/.autonomous/paradise-city/locksmith/audit/audit.jsonl
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional


@dataclass
class AuditEntry:
    """Single audit log entry."""

    timestamp: str
    who: str
    what_key: str
    action: str
    source_building: str
    result: str = "success"
    context: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        data = {
            "timestamp": self.timestamp,
            "who": self.who,
            "what_key": self.what_key,
            "action": self.action,
            "source_building": self.source_building,
            "result": self.result,
        }
        if self.context:
            data["context"] = self.context
        return data

    @classmethod
    def from_dict(cls, data: dict) -> AuditEntry:
        """Create entry from dictionary."""
        return cls(
            timestamp=data["timestamp"],
            who=data["who"],
            what_key=data["what_key"],
            action=data["action"],
            source_building=data["source_building"],
            result=data.get("result", "success"),
            context=data.get("context"),
        )


class AuditLog:
    """Audit trail manager for Locksmith credential access.

    Maintains an append-only JSONL log of all credential operations.
    Supports querying, filtering, and anomaly detection.
    """

    # Valid actions
    VALID_ACTIONS = {"read", "write", "rotate", "delete"}

    def __init__(self, log_path: Optional[Path] = None):
        """Initialize audit log.

        Args:
            log_path: Path to audit log file. Defaults to
                     ~/.autonomous/paradise-city/locksmith/audit/audit.jsonl
        """
        if log_path is None:
            base_dir = Path.home() / ".autonomous" / "paradise-city" / "locksmith" / "audit"
            log_path = base_dir / "audit.jsonl"

        self.log_path = Path(log_path)
        self._ensure_log_dir()

    def _ensure_log_dir(self) -> None:
        """Create audit directory if it doesn't exist."""
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_access(
        self,
        who: str,
        what_key: str,
        action: str,
        source_building: str,
        result: str = "success",
        context: Optional[str] = None,
    ) -> None:
        """Record a credential access event.

        Args:
            who: User or agent identifier
            what_key: Credential key name
            action: Action performed (read, write, rotate, delete)
            source_building: Building making the request
            result: Operation result (default: "success")
            context: Optional additional context

        Raises:
            ValueError: If action is not valid
        """
        if action not in self.VALID_ACTIONS:
            raise ValueError(
                f"Invalid action '{action}'. Must be one of: {', '.join(sorted(self.VALID_ACTIONS))}"
            )

        entry = AuditEntry(
            timestamp=datetime.utcnow().isoformat() + "Z",
            who=who,
            what_key=what_key,
            action=action,
            source_building=source_building,
            result=result,
            context=context,
        )

        # Append to JSONL file (append-only)
        with open(self.log_path, "a") as f:
            f.write(json.dumps(entry.to_dict()) + "\n")

    def get_access_log(self, key_name: Optional[str] = None, days: int = 30) -> List[AuditEntry]:
        """Read access log entries.

        Args:
            key_name: Optional key name to filter by
            days: Number of days to look back (default: 30)

        Returns:
            List of audit entries matching filters
        """
        if not self.log_path.exists():
            return []

        cutoff_time = datetime.utcnow() - timedelta(days=days)
        entries = []

        with open(self.log_path, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                try:
                    data = json.loads(line)
                    entry = AuditEntry.from_dict(data)

                    # Parse timestamp and check if within time range
                    entry_time = datetime.fromisoformat(entry.timestamp.rstrip("Z"))
                    if entry_time < cutoff_time:
                        continue

                    # Filter by key name if specified
                    if key_name and entry.what_key != key_name:
                        continue

                    entries.append(entry)

                except (json.JSONDecodeError, KeyError, ValueError):
                    # Skip malformed entries
                    continue

        return entries

    def detect_anomalous_access(self) -> List[dict]:
        """Detect unusual access patterns.

        Identifies:
        - Access from unexpected buildings
        - High frequency access (>10 accesses/hour for same key)
        - Failed access attempts
        - Unusual action sequences

        Returns:
            List of anomaly reports with details
        """
        if not self.log_path.exists():
            return []

        # Get last 7 days of activity
        entries = self.get_access_log(days=7)
        anomalies = []

        # Track patterns
        key_building_pairs = defaultdict(set)
        key_access_times = defaultdict(list)
        failed_attempts = []

        for entry in entries:
            # Track which buildings access which keys
            key_building_pairs[entry.what_key].add(entry.source_building)

            # Track access times for frequency analysis
            key_access_times[entry.what_key].append(
                datetime.fromisoformat(entry.timestamp.rstrip("Z"))
            )

            # Track failed attempts
            if entry.result != "success":
                failed_attempts.append(entry)

        # Detect anomaly 1: Access from unusual building
        # (if a key is normally accessed by 1-2 buildings, but suddenly accessed by a new one)
        for key, buildings in key_building_pairs.items():
            if len(buildings) > 3:
                anomalies.append(
                    {
                        "type": "unexpected_building_access",
                        "severity": "medium",
                        "key": key,
                        "buildings": sorted(buildings),
                        "detail": f"Key '{key}' accessed from {len(buildings)} different buildings",
                    }
                )

        # Detect anomaly 2: High frequency access
        for key, times in key_access_times.items():
            if len(times) < 2:
                continue

            # Sort times and check for bursts (>10 accesses within 1 hour)
            sorted_times = sorted(times)
            for i in range(len(sorted_times) - 10):
                window_start = sorted_times[i]
                window_end = sorted_times[i + 10]
                if (window_end - window_start) < timedelta(hours=1):
                    anomalies.append(
                        {
                            "type": "high_frequency_access",
                            "severity": "high",
                            "key": key,
                            "count": len(
                                [t for t in sorted_times if window_start <= t <= window_end]
                            ),
                            "time_window": f"{window_start.isoformat()} to {window_end.isoformat()}",
                            "detail": f"Key '{key}' accessed >10 times within 1 hour",
                        }
                    )
                    break

        # Detect anomaly 3: Failed access attempts
        if failed_attempts:
            # Group by key
            failed_by_key = defaultdict(list)
            for entry in failed_attempts:
                failed_by_key[entry.what_key].append(entry)

            for key, failures in failed_by_key.items():
                if len(failures) >= 3:
                    anomalies.append(
                        {
                            "type": "failed_access_attempts",
                            "severity": "high",
                            "key": key,
                            "count": len(failures),
                            "buildings": list(set(e.source_building for e in failures)),
                            "detail": f"Key '{key}' had {len(failures)} failed access attempts",
                        }
                    )

        # Detect anomaly 4: Unusual action sequences (delete without write)
        key_actions = defaultdict(list)
        for entry in entries:
            key_actions[entry.what_key].append(entry.action)

        for key, actions in key_actions.items():
            if "delete" in actions and "write" not in actions and "rotate" not in actions:
                anomalies.append(
                    {
                        "type": "suspicious_deletion",
                        "severity": "critical",
                        "key": key,
                        "actions": list(set(actions)),
                        "detail": f"Key '{key}' was deleted without prior write or rotate",
                    }
                )

        return anomalies

    def get_key_history(self, key_name: str, days: int = 90) -> List[AuditEntry]:
        """Get complete history for a specific key.

        Args:
            key_name: Key to get history for
            days: Number of days to look back (default: 90)

        Returns:
            List of audit entries for this key
        """
        return self.get_access_log(key_name=key_name, days=days)

    def get_building_activity(self, building_name: str, days: int = 30) -> List[AuditEntry]:
        """Get all activity from a specific building.

        Args:
            building_name: Building to get activity for
            days: Number of days to look back (default: 30)

        Returns:
            List of audit entries from this building
        """
        all_entries = self.get_access_log(days=days)
        return [e for e in all_entries if e.source_building == building_name]

    def rotate(self, keep_days: int = 365) -> int:
        """Rotate log file, keeping only recent entries.

        Args:
            keep_days: Number of days to keep (default: 365)

        Returns:
            Number of entries removed
        """
        if not self.log_path.exists():
            return 0

        cutoff_time = datetime.utcnow() - timedelta(days=keep_days)
        kept_entries = []
        removed_count = 0

        with open(self.log_path, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                try:
                    data = json.loads(line)
                    entry_time = datetime.fromisoformat(data["timestamp"].rstrip("Z"))

                    if entry_time >= cutoff_time:
                        kept_entries.append(line)
                    else:
                        removed_count += 1

                except (json.JSONDecodeError, KeyError, ValueError):
                    # Keep malformed entries for forensics
                    kept_entries.append(line)

        # Write back kept entries
        with open(self.log_path, "w") as f:
            for entry in kept_entries:
                f.write(entry + "\n")

        return removed_count
