#!/usr/bin/env python3
"""
Notification Preferences - User and building notification preferences.

Manages per-user and per-building notification settings.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .center import AlertSeverity

logger = logging.getLogger("paradise.notifications.preferences")


@dataclass
class UserPreferences:
    """Preferences for a specific user."""
    user_id: str
    username: str = ""
    telegram_id: Optional[str] = None
    email: Optional[str] = None
    
    # Notification settings
    enabled: bool = True
    quiet_hours_start: Optional[int] = None  # 0-23
    quiet_hours_end: Optional[int] = None    # 0-23
    
    # Severity preferences
    min_severity: AlertSeverity = AlertSeverity.INFO
    
    # Channel preferences
    channels: dict[str, bool] = field(default_factory=lambda: {
        "console": True,
        "telegram": True,
        "email": False,
    })
    
    # Building subscriptions
    subscribed_buildings: list[str] = field(default_factory=list)
    muted_buildings: list[str] = field(default_factory=list)
    
    # Type subscriptions
    subscribed_types: list[str] = field(default_factory=lambda: [
        "directive_complete",
        "directive_failed",
        "test_failure",
        "security_alert",
        "escalation_triggered",
    ])
    
    # Mentions
    mention_on_urgent: bool = True
    mention_on_critical: bool = True
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "telegram_id": self.telegram_id,
            "email": self.email,
            "enabled": self.enabled,
            "quiet_hours_start": self.quiet_hours_start,
            "quiet_hours_end": self.quiet_hours_end,
            "min_severity": self.min_severity.value,
            "channels": self.channels,
            "subscribed_buildings": self.subscribed_buildings,
            "muted_buildings": self.muted_buildings,
            "subscribed_types": self.subscribed_types,
            "mention_on_urgent": self.mention_on_urgent,
            "mention_on_critical": self.mention_on_critical,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> UserPreferences:
        """Create from dictionary."""
        return cls(
            user_id=data["user_id"],
            username=data.get("username", ""),
            telegram_id=data.get("telegram_id"),
            email=data.get("email"),
            enabled=data.get("enabled", True),
            quiet_hours_start=data.get("quiet_hours_start"),
            quiet_hours_end=data.get("quiet_hours_end"),
            min_severity=AlertSeverity(data.get("min_severity", "info")),
            channels=data.get("channels", {"console": True, "telegram": True, "email": False}),
            subscribed_buildings=data.get("subscribed_buildings", []),
            muted_buildings=data.get("muted_buildings", []),
            subscribed_types=data.get("subscribed_types", []),
            mention_on_urgent=data.get("mention_on_urgent", True),
            mention_on_critical=data.get("mention_on_critical", True),
        )
    
    def should_notify(self, severity: AlertSeverity, building: Optional[str] = None, notification_type: Optional[str] = None) -> bool:
        """Check if user should be notified for given parameters."""
        if not self.enabled:
            return False
        
        # Check severity
        severity_order = ["info", "warning", "error", "critical", "urgent"]
        if severity_order.index(severity.value) < severity_order.index(self.min_severity.value):
            return False
        
        # Check building
        if building:
            if self.muted_buildings and building in self.muted_buildings:
                return False
            if self.subscribed_buildings and building not in self.subscribed_buildings:
                return False
        
        # Check type
        if notification_type and self.subscribed_types:
            if notification_type not in self.subscribed_types:
                return False
        
        return True


@dataclass
class BuildingPreferences:
    """Preferences for a specific building."""
    building_id: str
    building_name: str = ""
    
    # Notification settings
    enabled: bool = True
    
    # Severity levels to send
    allowed_severities: list[str] = field(default_factory=lambda: [
        "info", "warning", "error", "critical", "urgent"
    ])
    
    # Channels to use
    channels: list[str] = field(default_factory=lambda: ["console", "telegram"])
    
    # Default mentions for urgent alerts
    default_mentions: list[str] = field(default_factory=list)
    
    # Rate limiting
    rate_limit_per_minute: int = 10
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "building_id": self.building_id,
            "building_name": self.building_name,
            "enabled": self.enabled,
            "allowed_severities": self.allowed_severities,
            "channels": self.channels,
            "default_mentions": self.default_mentions,
            "rate_limit_per_minute": self.rate_limit_per_minute,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> BuildingPreferences:
        """Create from dictionary."""
        return cls(
            building_id=data["building_id"],
            building_name=data.get("building_name", ""),
            enabled=data.get("enabled", True),
            allowed_severities=data.get("allowed_severities", ["info", "warning", "error", "critical", "urgent"]),
            channels=data.get("channels", ["console", "telegram"]),
            default_mentions=data.get("default_mentions", []),
            rate_limit_per_minute=data.get("rate_limit_per_minute", 10),
        )


class PreferenceManager:
    """
    Manages notification preferences for users and buildings.
    
    Persists preferences to JSON file.
    """
    
    def __init__(self, preferences_file: Optional[Path] = None):
        self.preferences_file = preferences_file or Path.home() / ".paradise-city" / "notifications" / "preferences.json"
        self.preferences_file.parent.mkdir(parents=True, exist_ok=True)
        
        self._users: dict[str, UserPreferences] = {}
        self._buildings: dict[str, BuildingPreferences] = {}
        
        self.logger = logging.getLogger("paradise.notifications.preferences")
        
        # Load saved preferences
        self.load()
        
        # Create default building preferences if none exist
        self._ensure_default_buildings()
    
    def _ensure_default_buildings(self) -> None:
        """Create default preferences for known buildings."""
        default_buildings = [
            "controltower",
            "factory",
            "testtrack",
            "repairshop",
            "customs",
            "embassy",
            "memory",
            "museum",
            "rnd",
            "postal",
            "streetsweeper",
            "immigration",
            "jail",
            "observability",
        ]
        
        for building_id in default_buildings:
            if building_id not in self._buildings:
                self._buildings[building_id] = BuildingPreferences(
                    building_id=building_id,
                    building_name=building_id.replace("_", " ").title(),
                )
        
        self.save()
    
    def get_user_preferences(self, user_id: str) -> UserPreferences:
        """Get preferences for a user."""
        if user_id not in self._users:
            self._users[user_id] = UserPreferences(user_id=user_id)
        return self._users[user_id]
    
    def get_building_preferences(self, building_id: Optional[str]) -> BuildingPreferences:
        """Get preferences for a building."""
        if not building_id or building_id not in self._buildings:
            # Return default preferences
            return BuildingPreferences(building_id=building_id or "default")
        return self._buildings[building_id]
    
    def update_user_preferences(self, prefs: UserPreferences) -> None:
        """Update user preferences."""
        self._users[prefs.user_id] = prefs
        self.save()
        self.logger.info(f"Updated preferences for user: {prefs.user_id}")
    
    def update_building_preferences(self, prefs: BuildingPreferences) -> None:
        """Update building preferences."""
        self._buildings[prefs.building_id] = prefs
        self.save()
        self.logger.info(f"Updated preferences for building: {prefs.building_id}")
    
    def list_users(self) -> list[UserPreferences]:
        """List all user preferences."""
        return list(self._users.values())
    
    def list_buildings(self) -> list[BuildingPreferences]:
        """List all building preferences."""
        return list(self._buildings.values())
    
    def get_users_for_notification(
        self,
        severity: AlertSeverity,
        building: Optional[str] = None,
        notification_type: Optional[str] = None,
    ) -> list[UserPreferences]:
        """Get all users who should receive a notification."""
        matching = []
        for user in self._users.values():
            if user.should_notify(severity, building, notification_type):
                matching.append(user)
        return matching
    
    def get_mentions(
        self,
        severity: AlertSeverity,
        building: Optional[str] = None,
    ) -> list[str]:
        """Get list of user IDs to mention for urgent/critical alerts."""
        mentions = []
        
        # Get from building defaults
        if building:
            building_prefs = self.get_building_preferences(building)
            mentions.extend(building_prefs.default_mentions)
        
        # Get from users who want mentions
        for user in self._users.values():
            if severity == AlertSeverity.URGENT and user.mention_on_urgent:
                mentions.append(user.user_id)
            elif severity == AlertSeverity.CRITICAL and user.mention_on_critical:
                mentions.append(user.user_id)
        
        return list(set(mentions))  # Deduplicate
    
    def save(self) -> None:
        """Save preferences to file."""
        try:
            data = {
                "users": {uid: u.to_dict() for uid, u in self._users.items()},
                "buildings": {bid: b.to_dict() for bid, b in self._buildings.items()},
            }
            with open(self.preferences_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save preferences: {e}")
    
    def load(self) -> None:
        """Load preferences from file."""
        if not self.preferences_file.exists():
            return
        
        try:
            with open(self.preferences_file) as f:
                data = json.load(f)
            
            for uid, udata in data.get("users", {}).items():
                self._users[uid] = UserPreferences.from_dict(udata)
            
            for bid, bdata in data.get("buildings", {}).items():
                self._buildings[bid] = BuildingPreferences.from_dict(bdata)
            
            self.logger.info(f"Loaded preferences for {len(self._users)} users, {len(self._buildings)} buildings")
            
        except Exception as e:
            self.logger.error(f"Failed to load preferences: {e}")
