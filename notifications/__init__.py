"""
Paradise Notifications - Alert & Notification System for Paradise City

The Notifications building handles alerting and notifications across the city:
- Event-based alerts (directive complete, test failure, etc.)
- Telegram bot integration for real-time alerts
- Notification rules and routing
- Notification history and logging
- User/building preferences
- @ mentions for urgent alerts

Usage:
    from notifications import NotificationCenter, AlertSeverity

    center = NotificationCenter()
    center.send_alert(
        title="Test Failed",
        message="TestTrack detected a failure",
        severity=AlertSeverity.ERROR,
        building="testtrack"
    )
"""

from .center import AlertSeverity, NotificationCenter, NotificationType
from .history import NotificationEntry, NotificationHistory
from .mentions import MentionParser, MentionResolver
from .preferences import BuildingPreferences, PreferenceManager, UserPreferences
from .rules import NotificationRule, RuleCondition, RuleEngine

__version__ = "0.1.0"
__all__ = [
    # Core
    "NotificationCenter",
    "AlertSeverity",
    "NotificationType",
    # Rules
    "NotificationRule",
    "RuleEngine",
    "RuleCondition",
    # History
    "NotificationHistory",
    "NotificationEntry",
    # Preferences
    "UserPreferences",
    "BuildingPreferences",
    "PreferenceManager",
    # Mentions
    "MentionResolver",
    "MentionParser",
]
