#!/usr/bin/env python3
"""
Notifications Examples - How to use the Paradise City Notifications building.
"""

from paradise import ParadiseCity
from notifications import (
    NotificationCenter,
    AlertSeverity,
    NotificationType,
    NotificationRule,
    RuleCondition,
    UserPreferences,
    BuildingPreferences,
)


def example_basic_alert():
    """Basic alert sending."""
    city = ParadiseCity()
    center = city.notifications
    
    # Simple info alert
    center.send_alert(
        title="System Check",
        message="Regular system check completed",
        severity=AlertSeverity.INFO,
    )
    
    # Warning alert with building
    center.send_alert(
        title="High Memory Usage",
        message="Memory usage above 80%",
        severity=AlertSeverity.WARNING,
        building="memory",
    )
    
    # Error alert
    center.send_alert(
        title="Test Failed",
        message="Unit tests failed in test_module.py",
        severity=AlertSeverity.ERROR,
        building="testtrack",
        metadata={"test_file": "test_module.py", "failures": 3},
    )


def example_urgent_with_mentions():
    """Urgent alert with @ mentions."""
    city = ParadiseCity()
    center = city.notifications
    
    # Urgent alerts trigger mentions
    center.send_alert(
        title="CRITICAL: System Down",
        message="The factory building is not responding",
        severity=AlertSeverity.URGENT,
        building="factory",
        mentions=["admin", "ops-team"],
    )


def example_typed_notifications():
    """Using notification types for automatic routing."""
    city = ParadiseCity()
    center = city.notifications
    
    # Directive completion
    center.send_alert(
        title="Directive Complete",
        message="Directive DIR-001 completed successfully",
        severity=AlertSeverity.INFO,
        notification_type=NotificationType.DIRECTIVE_COMPLETE,
        building="controltower",
    )
    
    # Test failure
    center.send_alert(
        title="Test Failure",
        message="Integration test failed",
        severity=AlertSeverity.ERROR,
        notification_type=NotificationType.TEST_FAILURE,
        building="testtrack",
    )
    
    # Security alert
    center.send_alert(
        title="Security Alert",
        message="Suspicious activity detected",
        severity=AlertSeverity.WARNING,
        notification_type=NotificationType.SECURITY_ALERT,
    )


def example_custom_rules():
    """Creating custom notification rules."""
    from notifications.rules import RuleEngine
    
    # Create a rule engine
    engine = RuleEngine()
    
    # Add a custom rule
    rule = NotificationRule(
        id="custom-factory-alerts",
        name="Factory Alerts",
        description="Route factory errors to console only",
        conditions=[
            {"type": RuleCondition.BUILDING_IS.value, "value": "factory"},
            {"type": RuleCondition.SEVERITY_AT_LEAST.value, "value": "error"},
        ],
        channels=["console"],  # Only console, not Telegram
        priority=50,
    )
    
    engine.add_rule(rule)
    print(f"Added rule: {rule.name}")
    
    # List all rules
    print("\nAll rules:")
    for r in engine.list_rules():
        print(f"  - {r.name} ({r.id})")


def example_user_preferences():
    """Setting up user preferences."""
    city = ParadiseCity()
    prefs_manager = city.notifications.preferences
    
    # Create user preferences
    user_prefs = UserPreferences(
        user_id="alice",
        username="Alice Smith",
        telegram_id="@alice_smith",
        email="alice@example.com",
        min_severity=AlertSeverity.WARNING,  # Only WARNING and above
        subscribed_buildings=["factory", "testtrack"],  # Only these buildings
        mention_on_urgent=True,
        mention_on_critical=True,
    )
    
    # Save preferences
    prefs_manager.update_user_preferences(user_prefs)
    print(f"Saved preferences for {user_prefs.username}")
    
    # Check if user should be notified
    should_notify = user_prefs.should_notify(
        severity=AlertSeverity.ERROR,
        building="factory",
        notification_type="test_failure",
    )
    print(f"Should notify user: {should_notify}")


def example_building_preferences():
    """Configuring building preferences."""
    city = ParadiseCity()
    prefs_manager = city.notifications.preferences
    
    # Get building preferences
    factory_prefs = prefs_manager.get_building_preferences("factory")
    
    # Customize
    factory_prefs.channels = ["console", "telegram"]
    factory_prefs.default_mentions = ["factory-admin"]
    factory_prefs.rate_limit_per_minute = 5  # Limit to 5 alerts per minute
    
    # Save
    prefs_manager.update_building_preferences(factory_prefs)
    print(f"Updated preferences for {factory_prefs.building_id}")


def example_history():
    """Working with notification history."""
    city = ParadiseCity()
    history = city.notifications.history
    
    # Get recent notifications
    recent = history.get_recent(limit=10)
    print(f"Recent notifications: {len(recent)}")
    
    # Filter by severity
    errors = history.get_recent(
        limit=10,
        severity=AlertSeverity.ERROR,
    )
    print(f"Recent errors: {len(errors)}")
    
    # Filter by building
    factory_alerts = history.get_recent(
        limit=10,
        building="factory",
    )
    print(f"Factory alerts: {len(factory_alerts)}")
    
    # Search
    results = history.search("critical")
    print(f"Search results: {len(results)}")
    
    # Statistics
    stats = history.get_stats(days=7)
    print(f"\nLast 7 days stats:")
    print(f"  Total: {stats['total']}")
    print(f"  By severity: {stats['by_severity']}")


def example_mentions():
    """Using mentions in notifications."""
    from notifications.mentions import MentionParser, MentionResolver
    
    parser = MentionParser()
    resolver = MentionResolver()
    
    # Parse mentions from text
    text = "Alert @admin @ops-team please check @all"
    mentions = parser.parse(text)
    
    print(f"Parsed mentions from: {text}")
    for m in mentions:
        print(f"  Type: {m.type}, Identifier: {m.identifier}")
        resolved = resolver.resolve(m)
        if resolved:
            print(f"    Resolved to: {resolved.resolved_id}")


def example_integration():
    """Integrating notifications with other buildings."""
    from notifications.integration import get_integration
    
    integration = get_integration()
    
    # Register auto-notifications for all buildings
    integration.register_all()
    print("Registered notifications for all buildings")
    
    # Send manual alert through integration
    integration.manual_alert(
        title="Custom Event",
        message="This is a custom alert from my script",
        severity="warning",
        building="my-building",
    )
    print("Manual alert sent")


def main():
    """Run all examples."""
    print("=" * 60)
    print("Paradise City Notifications Examples")
    print("=" * 60)
    
    examples = [
        ("Basic Alerts", example_basic_alert),
        ("Urgent with Mentions", example_urgent_with_mentions),
        ("Typed Notifications", example_typed_notifications),
        ("Custom Rules", example_custom_rules),
        ("User Preferences", example_user_preferences),
        ("Building Preferences", example_building_preferences),
        ("History", example_history),
        ("Mentions", example_mentions),
        ("Integration", example_integration),
    ]
    
    for name, example_func in examples:
        print(f"\n{'='*60}")
        print(f"Example: {name}")
        print("=" * 60)
        try:
            example_func()
        except Exception as e:
            print(f"Error: {e}")
    
    print("\n" + "=" * 60)
    print("Examples complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
