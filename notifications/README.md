# Paradise City Notifications Building

A comprehensive notification and alert system for Paradise City.

## Overview

The Notifications building provides:
- **Event-based alerts** - Automatic notifications for directive completion, test failures, etc.
- **Telegram bot integration** - Real-time alerts via Telegram
- **Notification rules** - Flexible routing and filtering
- **Notification history** - Persistent logging with search and stats
- **User/Building preferences** - Granular notification settings
- **@ Mentions** - Urgent alert mentions for key personnel

## Quick Start

```python
from paradise import ParadiseCity

# Get the notification center
city = ParadiseCity()
center = city.notifications

# Send an alert
center.send_alert(
    title="Test Failed",
    message="The test suite detected a failure in module X",
    severity="error",
    building="testtrack",
)
```

## CLI Usage

```bash
# Check status
python -m notifications.cli status

# Send a test alert
python -m notifications.cli send "Test Alert" "This is a test" --severity warning

# View recent history
python -m notifications.cli history --limit 20

# Show statistics
python -m notifications.cli stats --days 7

# List notification rules
python -m notifications.cli rules list

# Manage preferences
python -m notifications.cli prefs list-users
python -m notifications.cli prefs list-buildings
```

## Architecture

### Core Components

- **NotificationCenter** - Main entry point for sending alerts
- **AlertSeverity** - INFO, WARNING, ERROR, CRITICAL, URGENT
- **NotificationType** - DIRECTIVE_COMPLETE, TEST_FAILURE, etc.
- **NotificationChannel** - Console, Telegram (extensible)

### Rule Engine

Rules determine how notifications are routed:

```python
from notifications import NotificationRule, RuleCondition

rule = NotificationRule(
    id="my-rule",
    name="Critical Security Alerts",
    description="Route critical security alerts to Telegram",
    conditions=[
        {"type": RuleCondition.SEVERITY_AT_LEAST.value, "value": "critical"},
        {"type": RuleCondition.TYPE_IS.value, "value": "security_alert"},
    ],
    channels=["telegram"],
    priority=10,
)
```

### Preferences

Users and buildings have configurable preferences:

```python
from notifications import UserPreferences, BuildingPreferences

# User preferences
user_prefs = UserPreferences(
    user_id="alice",
    username="Alice Smith",
    telegram_id="@alice_smith",
    min_severity=AlertSeverity.WARNING,
    subscribed_buildings=["factory", "testtrack"],
)

# Building preferences
building_prefs = BuildingPreferences(
    building_id="factory",
    channels=["console", "telegram"],
    default_mentions=["admin", "ops-team"],
)
```

### @ Mentions

Mentions allow tagging users in urgent alerts:

```python
# In notification message or explicitly
center.send_alert(
    title="Urgent: System Down",
    message="The factory is offline @admin @ops-team",
    severity="urgent",
    mentions=["admin", "ops-team"],
)
```

Supported mention formats:
- `@username` - Specific user
- `@role:admin` - Role-based
- `@all` - All users

## Default Notification Rules

The system comes with built-in rules:

| Rule | Trigger | Severity | Channels |
|------|---------|----------|----------|
| directive-complete | Directive completed | INFO | Console, Telegram |
| directive-failed | Directive failed | ERROR | Console, Telegram |
| test-failure | Test failed | ERROR | Console, Telegram |
| critical-alerts | Any critical/urgent | CRITICAL+ | Console, Telegram |
| security-alerts | Security events | WARNING+ | Console, Telegram |
| building-health | Health issues | WARNING+ | Console, Telegram |
| escalation-triggered | Escalation | WARNING | Console, Telegram |
| urgent-mentions | Urgent alerts | URGENT | Console, Telegram + Mentions |

## Telegram Integration

### Setup

1. Create a Telegram bot via @BotFather
2. Set the token:
   ```bash
   export TELEGRAM_BOT_TOKEN="your-bot-token"
   export TELEGRAM_CHAT_ID="your-chat-id"
   ```

3. The bot will start automatically with the notification center

### Bot Commands

- `/start` - Get started with the bot
- `/status` - Check notification system status
- `/alerts` - Get recent alerts

## History and Logging

Notifications are persisted to `~/.paradise-city/notifications/history.jsonl`:

```python
# Get recent notifications
recent = center.history.get_recent(limit=50)

# Search history
results = center.history.search("critical")

# Get statistics
stats = center.history.get_stats(days=7)

# Export to file
center.history.export(Path("notifications.csv"), format="csv")
```

## Integration with Other Buildings

The notifications system integrates with:

- **Control Tower** - Directive completion/failure alerts
- **Test Track** - Test pass/fail notifications
- **Street Sweeper** - Building health alerts
- **Custom events** - Any building can send alerts

```python
# Manual integration
from notifications.integration import get_integration

integration = get_integration()
integration.register_all()  # Auto-wire all buildings

# Send manual alert
integration.manual_alert(
    title="Custom Event",
    message="Something happened",
    severity="warning",
    building="my-building",
)
```

## Configuration

Configuration files are stored in `~/.paradise-city/notifications/`:

- `preferences.json` - User and building preferences
- `history.jsonl` - Notification history
- `rules.json` - Custom notification rules

## Testing

```bash
# Run tests
python -m pytest notifications/test_notifications.py -v
```

## Extending

### Custom Channel

```python
from notifications.center import NotificationChannel

class SlackChannel(NotificationChannel):
    async def send(self, notification):
        # Send to Slack
        pass

center.channels["slack"] = SlackChannel()
```

### Custom Rule

```python
from notifications import RuleEngine

engine = RuleEngine()
engine.add_rule(my_custom_rule)
```

## License

Part of Paradise City - see project root for license.
