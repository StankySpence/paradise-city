# 📢 Notifications Building

## Overview

| Attribute | Value |
|-----------|-------|
| **Purpose** | Alerts, Telegram integration, messaging |
| **Metaphor** | City alert system - broadcasting important information |
| **Status** | Active |
| **Annex** | Commons Annex (Shared Services) |

The Notifications building provides a comprehensive alert and messaging system for Paradise City. It handles event-based notifications, Telegram bot integration, notification rules, and user preferences.

---

## Purpose & Responsibilities

### Core Functions

1. **Event-Based Alerts**
   - Automatic notifications for directive completion
   - Test failure alerts
   - System health warnings
   - Escalation notifications

2. **Telegram Integration**
   - Real-time alerts via Telegram bot
   - Interactive bot commands
   - User mentions and urgent alerts

3. **Notification Rules**
   - Flexible routing and filtering
   - Building-specific rules
   - Severity-based routing

4. **Notification History**
   - Persistent logging with search
   - Statistics and analytics
   - Export capabilities

5. **Preferences Management**
   - User notification settings
   - Building notification preferences
   - Granular control per event type

---

## API / Interface

### Python API

```python
from notifications.center import NotificationCenter, AlertSeverity
from notifications.rules import RuleEngine, NotificationRule
from notifications.preferences import UserPreferences, BuildingPreferences
from notifications.history import NotificationHistory

# Get notification center
center = NotificationCenter()

# Send alert
center.send_alert(
    title="Test Failed",
    message="Authentication test failed with timeout",
    severity=AlertSeverity.ERROR,
    building="testtrack",
    metadata={"test_name": "test_auth", "duration": 30.5},
)

# Send with mentions (urgent)
center.send_alert(
    title="Critical: System Down",
    message="Factory building is offline",
    severity=AlertSeverity.CRITICAL,
    mentions=["admin", "ops-team"],
)

# Rule engine
engine = RuleEngine()
engine.add_rule(NotificationRule(
    id="critical-security",
    name="Critical Security Alerts",
    conditions=[
        {"type": "severity_at_least", "value": "critical"},
        {"type": "type_is", "value": "security_alert"},
    ],
    channels=["telegram"],
    priority=10,
))

# User preferences
prefs = UserPreferences(
    user_id="alice",
    username="Alice Smith",
    telegram_id="@alice_smith",
    min_severity=AlertSeverity.WARNING,
    subscribed_buildings=["factory", "testtrack"],
)
center.set_user_preferences(prefs)

# Query history
history = NotificationHistory()
recent = history.get_recent(limit=50)
search_results = history.search("critical")
stats = history.get_stats(days=7)
```

### CLI Interface

```bash
# Check status
python -m notifications.cli status

# Send test alert
python -m notifications.cli send "Test Alert" "This is a test" \
    --severity warning --building factory

# View recent history
python -m notifications.cli history --limit 20

# Show statistics
python -m notifications.cli stats --days 7

# List notification rules
python -m notifications.cli rules list

# Add rule
python -m notifications.cli rules add --name "My Rule" \
    --condition "severity=error" --channel telegram

# Manage preferences
python -m notifications.cli prefs list-users
python -m notifications.cli prefs set-user alice \
    --telegram @alice --min-severity warning

# Manage building preferences
python -m notifications.cli prefs list-buildings
python -m notifications.cli prefs set-building factory \
    --channels console,telegram
```

### Telegram Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Get started with the bot |
| `/status` | Check notification system status |
| `/alerts` | Get recent alerts |
| `/subscribe <building>` | Subscribe to building alerts |
| `/unsubscribe <building>` | Unsubscribe from building alerts |

---

## Integration Points

### Receives From

| Building | Data | Purpose |
|----------|------|---------|
| **Control Tower** | Directive events | Completion/failure alerts |
| **Test Track** | Test results | Pass/fail notifications |
| **Factory** | Ticket events | Work status updates |
| **Street Sweeper** | Health checks | System health alerts |
| **All Buildings** | Custom events | Building-specific alerts |

### Sends To

| Building | Data | Purpose |
|----------|------|---------|
| **Telegram** | Alert messages | User notifications |
| **History** | Notification records | Persistence |
| **Console** | Log messages | Local output |

### Event Types

```python
class NotificationType(Enum):
    DIRECTIVE_COMPLETE = "directive_complete"
    DIRECTIVE_FAILED = "directive_failed"
    TEST_PASSED = "test_passed"
    TEST_FAILURE = "test_failure"
    BUILDING_HEALTH = "building_health"
    SECURITY_ALERT = "security_alert"
    ESCALATION_TRIGGERED = "escalation_triggered"
    SYSTEM_EVENT = "system_event"
    CUSTOM = "custom"
```

---

## Example Usage

### Basic Alert Flow

```python
from notifications.center import NotificationCenter, AlertSeverity

# Get the notification center
center = NotificationCenter()

# Send informational alert
center.send_alert(
    title="Directive Completed",
    message="OAuth implementation directive completed successfully",
    severity=AlertSeverity.INFO,
    building="factory",
    type="directive_complete",
)

# Send error alert
center.send_alert(
    title="Test Failed",
    message="Authentication tests failed in pipeline",
    severity=AlertSeverity.ERROR,
    building="testtrack",
    metadata={
        "failed_tests": 3,
        "total_tests": 15,
        "duration": "45s",
    },
)

# Send critical alert with mentions
center.send_alert(
    title="CRITICAL: Factory Offline",
    message="Factory building has stopped responding",
    severity=AlertSeverity.CRITICAL,
    mentions=["admin", "ops-team", "@sre_oncall"],
)
```

### Custom Notification Rules

```python
from notifications.rules import RuleEngine, NotificationRule, RuleCondition

engine = RuleEngine()

# Rule for security alerts
security_rule = NotificationRule(
    id="security-alerts",
    name="Security Alert Routing",
    description="Route security alerts to security team",
    conditions=[
        {"type": RuleCondition.TYPE_IS.value, "value": "security_alert"},
    ],
    channels=["telegram"],
    priority=100,  # High priority
    default_mentions=["security-team"],
)

# Rule for test failures in production
prod_test_rule = NotificationRule(
    id="prod-test-failures",
    name="Production Test Failures",
    conditions=[
        {"type": RuleCondition.TYPE_IS.value, "value": "test_failure"},
        {"type": RuleCondition.METADATA_CONTAINS.value, "key": "environment", "value": "production"},
    ],
    channels=["telegram", "console"],
    priority=90,
)

engine.add_rule(security_rule)
engine.add_rule(prod_test_rule)
```

### User Preferences

```python
from notifications.preferences import UserPreferences, AlertSeverity

# Create user preferences
alice_prefs = UserPreferences(
    user_id="alice",
    username="Alice Smith",
    telegram_id="@alice_smith",
    email="alice@example.com",
    min_severity=AlertSeverity.WARNING,  # Only WARNING and above
    subscribed_buildings=["factory", "testtrack", "controltower"],
    muted_types=["test_passed"],  # Don't notify on test passes
    notification_hours={  # Only notify during work hours
        "start": 9,
        "end": 18,
    },
)

center.set_user_preferences(alice_prefs)

# Building preferences
from notifications.preferences import BuildingPreferences

factory_prefs = BuildingPreferences(
    building_id="factory",
    channels=["console", "telegram"],
    default_mentions=["factory-team"],
    min_severity=AlertSeverity.INFO,
)

center.set_building_preferences(factory_prefs)
```

### Notification History

```python
from notifications.history import NotificationHistory

history = NotificationHistory()

# Get recent notifications
recent = history.get_recent(limit=50)
for notification in recent:
    print(f"[{notification.severity}] {notification.title}")

# Search history
results = history.search("critical", days=7)
print(f"Found {len(results)} critical alerts in last 7 days")

# Get statistics
stats = history.get_stats(days=30)
print(f"Total alerts: {stats.total}")
print(f"By severity: {stats.by_severity}")
print(f"By building: {stats.by_building}")

# Export to CSV
history.export(
    path="notifications.csv",
    format="csv",
    days=30,
)
```

### Integration with Other Buildings

```python
from notifications.integration import get_integration

# Get integration helper
integration = get_integration()

# Auto-wire all buildings
integration.register_all()

# Manual building integration
from notifications.center import NotificationCenter

def on_test_completed(result):
    center = NotificationCenter()
    if result.success:
        center.send_alert(
            title="Tests Passed",
            message=f"All {result.total_tests} tests passed",
            severity=AlertSeverity.INFO,
            building="testtrack",
        )
    else:
        center.send_alert(
            title="Tests Failed",
            message=f"{result.failed_tests} of {result.total_tests} tests failed",
            severity=AlertSeverity.ERROR,
            building="testtrack",
        )
```

---

## Configuration

### Directory Structure

```
~/.paradise-city/notifications/
├── preferences.json     # User and building preferences
├── rules.json          # Custom notification rules
├── history.jsonl       # Notification history (JSON Lines)
└── telegram_session/   # Telegram bot session data
```

### Default Rules

| Rule ID | Trigger | Severity | Channels |
|---------|---------|----------|----------|
| directive-complete | Directive completed | INFO | Console, Telegram |
| directive-failed | Directive failed | ERROR | Console, Telegram |
| test-failure | Test failed | ERROR | Console, Telegram |
| critical-alerts | Any critical/urgent | CRITICAL+ | Console, Telegram |
| security-alerts | Security events | WARNING+ | Console, Telegram |
| building-health | Health issues | WARNING+ | Console, Telegram |
| escalation-triggered | Escalation | WARNING | Console, Telegram |
| urgent-mentions | Urgent alerts | URGENT | Console, Telegram + Mentions |

### Alert Severities

```python
class AlertSeverity(Enum):
    INFO = "info"           # General information
    WARNING = "warning"     # Attention needed
    ERROR = "error"         # Problem occurred
    CRITICAL = "critical"   # Serious problem
    URGENT = "urgent"       # Immediate action required
```

### Mention Formats

| Format | Description | Example |
|--------|-------------|---------|
| `@username` | Specific user | `@alice` |
| `@role:name` | Role-based | `@role:admin` |
| `@all` | All users | `@all` |
| `@building:name` | Building team | `@building:factory` |

---

## Telegram Setup

### Environment Variables

```bash
export TELEGRAM_BOT_TOKEN="your-bot-token"
export TELEGRAM_CHAT_ID="your-chat-id"
```

### Bot Creation

1. Message @BotFather on Telegram
2. Create new bot with `/newbot`
3. Copy the token
4. Set `TELEGRAM_BOT_TOKEN`
5. Get chat ID by messaging bot and checking:
   ```bash
   curl https://api.telegram.org/bot<token>/getUpdates
   ```

### Bot Features

- Receive real-time alerts
- Query system status
- Subscribe/unsubscribe to buildings
- Interactive commands

---

## Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Delivery Rate** | % alerts successfully sent | > 99% |
| **Latency** | Time from event to notification | < 5s |
| **False Positive Rate** | Unnecessary alerts | < 5% |
| **User Engagement** | % alerts acknowledged | > 80% |

### Health Commands

```bash
# Notification queue depth
python -m notifications.cli status

# Recent delivery rate
python -m notifications.cli stats --days 1

# Rule effectiveness
python -m notifications.cli rules stats
```

---

## Anti-Patterns

| Anti-Pattern | Why Bad | Fix |
|--------------|---------|-----|
| **Alert Fatigue** | Important alerts ignored | Rate limiting, batching |
| **No Severity Levels** | Can't prioritize | Use proper severity |
| **Missing Context** | Hard to diagnose | Include metadata |
| **Silent Failures** | Don't know it's broken | Self-monitoring |
| **Over-Notification** | Users ignore all alerts | Respect preferences |

---

## Decision Trees

### Alert Routing
```
Alert Generated
       │
       ▼
┌─────────────────────┐
│ Check building prefs│
└──────────┬──────────┘
       │
       ▼
┌─────────────────────┐
│ Severity >= min?    │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Continue   │    DROP
    │      │
    ▼      │
┌─────────────────────┐
│ Match rules         │
└──────────┬──────────┘
       │
       ▼
┌─────────────────────┐
│ Apply channels      │
│ (console, telegram) │
└──────────┬──────────┘
       │
       ▼
┌─────────────────────┐
│ Send mentions?      │
└──────────┬──────────┘
   Yes     │      No
    ↓      │       ↓
Add       │    Log only
mentions  │
    ↓     │
┌────┴────┐
▼         ▼
Telegram  Console
```

---

## Related Documentation

- [Control Tower](./controltower.md) - Directive events
- [Test Track](./testtrack.md) - Test results
- [Factory](./factory.md) - Work status
- [Street Sweeper](./streetsweeper.md) - Health alerts
