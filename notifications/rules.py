#!/usr/bin/env python3
"""
Notification Rules - Rule engine for alert routing and filtering.

Defines conditions and actions for notification routing.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from .center import AlertSeverity, Notification, NotificationType

logger = logging.getLogger("paradise.notifications.rules")


class RuleCondition(Enum):
    """Predefined rule conditions."""

    SEVERITY_IS = "severity_is"
    SEVERITY_AT_LEAST = "severity_at_least"
    BUILDING_IS = "building_is"
    TYPE_IS = "type_is"
    MESSAGE_CONTAINS = "message_contains"
    SOURCE_IS = "source_is"
    TIME_BETWEEN = "time_between"
    CUSTOM = "custom"


@dataclass
class NotificationRule:
    """
    A notification routing rule.

    Rules define when and where notifications should be sent.
    """

    id: str
    name: str
    description: str
    enabled: bool = True

    # Conditions (all must match)
    conditions: list[dict] = field(default_factory=list)

    # Actions
    channels: list[str] = field(default_factory=list)  # Channels to send to
    severity_override: Optional[AlertSeverity] = None
    add_mentions: list[str] = field(default_factory=list)
    suppress: bool = False  # If True, drop matching notifications

    # Metadata
    created_at: datetime = field(default_factory=datetime.now)
    priority: int = 100  # Lower = higher priority

    def matches(self, notification: Notification) -> bool:
        """Check if notification matches this rule."""
        for condition in self.conditions:
            if not self._check_condition(condition, notification):
                return False
        return True

    def _check_condition(self, condition: dict, notification: Notification) -> bool:
        """Check a single condition."""
        cond_type = condition.get("type")
        value = condition.get("value")

        if cond_type == RuleCondition.SEVERITY_IS.value:
            return notification.severity.value == value

        elif cond_type == RuleCondition.SEVERITY_AT_LEAST.value:
            severity_order = ["info", "warning", "error", "critical", "urgent"]
            notification_idx = severity_order.index(notification.severity.value)
            value_idx = severity_order.index(value)
            return notification_idx >= value_idx

        elif cond_type == RuleCondition.BUILDING_IS.value:
            return notification.building == value

        elif cond_type == RuleCondition.TYPE_IS.value:
            return notification.notification_type.value == value

        elif cond_type == RuleCondition.MESSAGE_CONTAINS.value:
            return value.lower() in notification.message.lower()

        elif cond_type == RuleCondition.SOURCE_IS.value:
            return notification.source == value

        elif cond_type == RuleCondition.TIME_BETWEEN.value:
            current_hour = datetime.now().hour
            start_hour = condition.get("start", 0)
            end_hour = condition.get("end", 23)
            return start_hour <= current_hour <= end_hour

        elif cond_type == RuleCondition.CUSTOM.value:
            # Custom condition with callable
            custom_fn = condition.get("fn")
            if callable(custom_fn):
                return custom_fn(notification)
            return False

        return True

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "enabled": self.enabled,
            "conditions": self.conditions,
            "channels": self.channels,
            "severity_override": self.severity_override.value if self.severity_override else None,
            "add_mentions": self.add_mentions,
            "suppress": self.suppress,
            "created_at": self.created_at.isoformat(),
            "priority": self.priority,
        }

    @classmethod
    def from_dict(cls, data: dict) -> NotificationRule:
        """Create from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            enabled=data.get("enabled", True),
            conditions=data.get("conditions", []),
            channels=data.get("channels", []),
            severity_override=AlertSeverity(data["severity_override"])
            if data.get("severity_override")
            else None,
            add_mentions=data.get("add_mentions", []),
            suppress=data.get("suppress", False),
            created_at=datetime.fromisoformat(data["created_at"]),
            priority=data.get("priority", 100),
        )


class RuleEngine:
    """
    Engine for evaluating notification rules.

    Manages rule registration, evaluation, and execution.
    """

    def __init__(self, rules_file: Optional[Path] = None):
        self.rules_file = rules_file
        self.rules: list[NotificationRule] = []
        self.logger = logging.getLogger("paradise.notifications.rules")

        # Load default rules
        self._load_default_rules()

        # Load saved rules
        if rules_file and rules_file.exists():
            self.load_rules()

    def _load_default_rules(self):
        """Load built-in notification rules."""
        defaults = [
            # Directive completion
            NotificationRule(
                id="directive-complete",
                name="Directive Complete",
                description="Notify when directives complete successfully",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.DIRECTIVE_COMPLETE.value,
                    },
                ],
                channels=["console", "telegram"],
                priority=100,
            ),
            # Directive failure
            NotificationRule(
                id="directive-failed",
                name="Directive Failed",
                description="Alert on directive failures",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.DIRECTIVE_FAILED.value,
                    },
                ],
                channels=["console", "telegram"],
                severity_override=AlertSeverity.ERROR,
                priority=50,
            ),
            # Test failures
            NotificationRule(
                id="test-failure",
                name="Test Failure",
                description="Alert on test failures",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.TEST_FAILURE.value,
                    },
                ],
                channels=["console", "telegram"],
                severity_override=AlertSeverity.ERROR,
                priority=40,
            ),
            # Critical alerts always go to Telegram
            NotificationRule(
                id="critical-alerts",
                name="Critical Alerts",
                description="All critical and urgent alerts go to all channels",
                conditions=[
                    {"type": RuleCondition.SEVERITY_AT_LEAST.value, "value": "critical"},
                ],
                channels=["console", "telegram"],
                priority=10,
            ),
            # Security alerts
            NotificationRule(
                id="security-alerts",
                name="Security Alerts",
                description="All security-related alerts",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.SECURITY_ALERT.value,
                    },
                ],
                channels=["console", "telegram"],
                severity_override=AlertSeverity.WARNING,
                priority=20,
            ),
            # Building health issues
            NotificationRule(
                id="building-health",
                name="Building Health",
                description="Alert on building health issues",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.BUILDING_HEALTH.value,
                    },
                    {"type": RuleCondition.SEVERITY_AT_LEAST.value, "value": "warning"},
                ],
                channels=["console", "telegram"],
                priority=60,
            ),
            # Escalations
            NotificationRule(
                id="escalation-triggered",
                name="Escalation Triggered",
                description="Notify when escalations are triggered",
                conditions=[
                    {
                        "type": RuleCondition.TYPE_IS.value,
                        "value": NotificationType.ESCALATION_TRIGGERED.value,
                    },
                ],
                channels=["console", "telegram"],
                severity_override=AlertSeverity.WARNING,
                priority=30,
            ),
            # Urgent mentions
            NotificationRule(
                id="urgent-mentions",
                name="Urgent Mentions",
                description="Add admin mention to urgent alerts",
                conditions=[
                    {"type": RuleCondition.SEVERITY_IS.value, "value": "urgent"},
                ],
                channels=["console", "telegram"],
                add_mentions=["admin"],
                priority=5,
            ),
        ]

        self.rules.extend(defaults)
        self.logger.info(f"Loaded {len(defaults)} default notification rules")

    def add_rule(self, rule: NotificationRule) -> None:
        """Add a new rule."""
        self.rules.append(rule)
        # Sort by priority
        self.rules.sort(key=lambda r: r.priority)
        self.save_rules()
        self.logger.info(f"Added rule: {rule.name}")

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a rule by ID."""
        for i, rule in enumerate(self.rules):
            if rule.id == rule_id:
                del self.rules[i]
                self.save_rules()
                self.logger.info(f"Removed rule: {rule_id}")
                return True
        return False

    def get_rule(self, rule_id: str) -> Optional[NotificationRule]:
        """Get a rule by ID."""
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        return None

    def evaluate(self, notification: Notification) -> dict:
        """
        Evaluate all rules against a notification.

        Returns:
            Dict with 'channels', 'severity', 'mentions', 'suppress'
        """
        result = {
            "channels": set(),
            "severity": notification.severity,
            "mentions": list(notification.mentions),
            "suppress": False,
        }

        for rule in self.rules:
            if not rule.enabled:
                continue

            if rule.matches(notification):
                self.logger.debug(f"Rule matched: {rule.name}")

                if rule.suppress:
                    result["suppress"] = True
                    return result

                result["channels"].update(rule.channels)

                if rule.severity_override:
                    result["severity"] = rule.severity_override

                result["mentions"].extend(rule.add_mentions)

        return {
            "channels": list(result["channels"]),
            "severity": result["severity"],
            "mentions": list(set(result["mentions"])),  # Deduplicate
            "suppress": result["suppress"],
        }

    def save_rules(self) -> None:
        """Save rules to file."""
        if not self.rules_file:
            return

        try:
            self.rules_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.rules_file, "w") as f:
                rules_data = [r.to_dict() for r in self.rules]
                json.dump(rules_data, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save rules: {e}")

    def load_rules(self) -> None:
        """Load rules from file."""
        if not self.rules_file or not self.rules_file.exists():
            return

        try:
            with open(self.rules_file) as f:
                rules_data = json.load(f)

            # Only load custom rules (not defaults)
            default_ids = {r.id for r in self._get_default_rules()}

            for data in rules_data:
                if data["id"] not in default_ids:
                    rule = NotificationRule.from_dict(data)
                    self.rules.append(rule)

            # Sort by priority
            self.rules.sort(key=lambda r: r.priority)
            self.logger.info(f"Loaded {len(self.rules)} rules from {self.rules_file}")

        except Exception as e:
            self.logger.error(f"Failed to load rules: {e}")

    def _get_default_rules(self) -> list[NotificationRule]:
        """Get default rules (used for filtering)."""
        engine = RuleEngine.__new__(RuleEngine)
        engine.rules = []
        engine._load_default_rules()
        return engine.rules

    def list_rules(self) -> list[NotificationRule]:
        """List all rules."""
        return self.rules.copy()
