# Control Tower Configuration Files

This directory contains configuration files for the Control Tower orchestration system.

## Configuration Files

### buildings.json

Defines the capabilities and resource limits for each building in Paradise City.

**Structure:**
```json
{
    "building_name": {
        "capabilities": ["action1", "action2"],  // What the building can do
        "stations": ["station1", "station2"],    // Available stations (Factory only)
        "max_concurrent_tickets": 10,            // Max parallel work items
        "cost_per_hour": 5.0,                    // Cost in dollars per hour
        "accepts_execution_plans": true          // Whether building accepts detailed plans
    }
}
```

**Buildings:**
- `factory`: Implementation and building work
- `testtrack`: Testing and validation
- `repairshop`: Debugging and repairs

### routing_rules.json

Defines patterns for routing work to appropriate buildings.

**Structure:**
```json
{
    "patterns": [
        {
            "pattern": "regex_pattern",          // Regex to match work description
            "building": "target_building",       // Where to route matching work
            "confidence": 0.9,                   // Confidence score (0.0-1.0)
            "keywords": ["key1", "key2"]         // Additional keywords to check
        }
    ],
    "default_building": "factory",               // Fallback if no pattern matches
    "multi_building_keywords": ["integrate"]     // Keywords indicating multi-building work
}
```

**Pattern Matching:**
- Patterns are evaluated in order
- First matching pattern with confidence > 0.8 is used
- If no pattern matches, default_building is used
- Multi-building keywords trigger coordination across buildings

### escalation_policy.json

Defines actions to take when thresholds are violated.

**Structure:**
```json
{
    "violation_type": {
        "action": "action_name",                 // What to do when violated
        "threshold_multiplier": 1.5,             // How much over threshold triggers
        "max_extensions": 2,                     // Max times to extend (optional)
        "max_retries": 3,                        // Max retry attempts (optional)
        "notify_user": true,                     // Whether to notify user (optional)
        "threshold_minutes": 5                   // Specific threshold (optional)
    }
}
```

**Violation Types:**
- `time_exceeded`: Work took longer than estimated
- `cost_exceeded`: Work cost more than budgeted
- `turns_exceeded`: Too many agent turns used
- `quality_failed`: Quality checks failed
- `blocked_too_long`: Work blocked waiting for input
- `deadlock_detected`: Circular dependency detected

**Actions:**
- `notify`: Alert Control Tower operator
- `extend`: Extend thresholds and continue
- `abort`: Stop work immediately
- `route_repair`: Send to Repair Shop
- `escalate_user`: Notify user for decision

### resource_limits.json

Defines resource allocation limits across the system.

**Structure:**
```json
{
    "global": {
        "max_concurrent_directives": 20,         // Max active directives
        "max_concurrent_plans": 10,              // Max plans being created
        "max_plan_iterations": 5,                // Max planning iterations
        "plan_timeout_minutes": 30               // Max time for planning
    },
    "building_name": {
        "max_concurrent_tickets": 10,            // Max parallel tickets
        "max_ticket_time_minutes": 60,           // Max time per ticket
        "max_ticket_cost_dollars": 10.0,         // Max cost per ticket
        "max_ticket_turns": 50                   // Max agent turns per ticket
    },
    "thresholds": {
        "time_warning_percent": 75,              // Warn at 75% of time limit
        "cost_warning_percent": 75,              // Warn at 75% of cost limit
        "turns_warning_percent": 80              // Warn at 80% of turn limit
    }
}
```

**Resource Categories:**
- `global`: System-wide limits
- `factory`: Factory-specific limits
- `testtrack`: Test Track-specific limits
- `repairshop`: Repair Shop-specific limits
- `thresholds`: Warning thresholds (percentage of limit)

## Usage

### Loading Configurations

```python
import json
from pathlib import Path

CONFIG_DIR = Path(__file__).parent / "config"

def load_config(config_name: str) -> dict:
    """Load a configuration file."""
    config_path = CONFIG_DIR / f"{config_name}.json"
    with open(config_path, 'r') as f:
        return json.load(f)

# Load configurations
buildings = load_config("buildings")
routing_rules = load_config("routing_rules")
escalation_policy = load_config("escalation_policy")
resource_limits = load_config("resource_limits")
```

### Example: Routing Work

```python
import re
from typing import Optional

def route_work(description: str, routing_rules: dict) -> str:
    """Route work based on description."""
    for rule in routing_rules["patterns"]:
        if re.search(rule["pattern"], description, re.IGNORECASE):
            # Check keywords for additional confidence
            keyword_match = any(
                keyword in description.lower() 
                for keyword in rule["keywords"]
            )
            if keyword_match or rule["confidence"] >= 0.9:
                return rule["building"]
    
    return routing_rules["default_building"]
```

### Example: Checking Escalation

```python
def check_escalation(ticket: dict, policy: dict) -> Optional[str]:
    """Check if ticket should be escalated."""
    # Check time exceeded
    if ticket["elapsed_minutes"] > ticket["max_minutes"]:
        time_policy = policy["time_exceeded"]
        multiplier = time_policy["threshold_multiplier"]
        if ticket["elapsed_minutes"] > ticket["max_minutes"] * multiplier:
            return time_policy["action"]
    
    # Check cost exceeded
    if ticket["cost"] > ticket["max_cost"]:
        cost_policy = policy["cost_exceeded"]
        multiplier = cost_policy["threshold_multiplier"]
        if ticket["cost"] > ticket["max_cost"] * multiplier:
            return cost_policy["action"]
    
    return None
```

### Example: Resource Allocation

```python
def can_accept_work(building: str, buildings_config: dict, 
                    resource_limits: dict) -> bool:
    """Check if building can accept more work."""
    building_info = buildings_config[building]
    limits = resource_limits[building]
    
    # Check concurrent ticket limit
    current_tickets = get_active_tickets(building)
    if current_tickets >= limits["max_concurrent_tickets"]:
        return False
    
    return True
```

## Configuration Validation

All configuration files are validated on load to ensure:
- Valid JSON syntax
- Required fields present
- Valid data types
- Reasonable value ranges

To validate configurations manually:

```bash
python3 -c "
import json
for config in ['buildings', 'routing_rules', 'escalation_policy', 'resource_limits']:
    with open(f'controltower/config/{config}.json') as f:
        json.load(f)
    print(f'✓ {config}.json is valid')
"
```

## Modifying Configurations

### Adding a New Building

1. Add entry to `buildings.json`:
```json
{
    "new_building": {
        "capabilities": ["capability1", "capability2"],
        "max_concurrent_tickets": 5,
        "cost_per_hour": 3.0,
        "accepts_execution_plans": false
    }
}
```

2. Add routing pattern to `routing_rules.json`:
```json
{
    "pattern": "pattern_for_new_building",
    "building": "new_building",
    "confidence": 0.9,
    "keywords": ["keyword1", "keyword2"]
}
```

3. Add resource limits to `resource_limits.json`:
```json
{
    "new_building": {
        "max_concurrent_tickets": 5,
        "max_ticket_time_minutes": 45,
        "max_ticket_cost_dollars": 7.5
    }
}
```

### Adjusting Escalation Policy

To make escalation more/less aggressive:

- **More aggressive**: Lower `threshold_multiplier` values
- **Less aggressive**: Raise `threshold_multiplier` values
- **More retries**: Increase `max_extensions` or `max_retries`
- **Fewer retries**: Decrease `max_extensions` or `max_retries`

### Tuning Resource Limits

Monitor system performance and adjust:

- **High load**: Decrease `max_concurrent_*` values
- **Underutilized**: Increase `max_concurrent_*` values
- **Frequent timeouts**: Increase `max_*_time_minutes` values
- **Cost overruns**: Decrease `max_*_cost_dollars` values

## Best Practices

1. **Version Control**: Always commit config changes with clear messages
2. **Testing**: Test config changes in development before production
3. **Backup**: Keep backups of working configurations
4. **Documentation**: Document why specific values were chosen
5. **Monitoring**: Monitor metrics after config changes
6. **Gradual Changes**: Make incremental adjustments, not large jumps
7. **Validation**: Always validate JSON syntax after editing

## Troubleshooting

### Work Not Routing Correctly

1. Check `routing_rules.json` patterns
2. Verify pattern regex is correct
3. Check confidence thresholds
4. Review keywords for matches
5. Check default_building fallback

### Escalations Too Frequent

1. Review `escalation_policy.json` thresholds
2. Increase `threshold_multiplier` values
3. Increase `max_extensions` or `max_retries`
4. Check if resource limits are too restrictive

### Resource Exhaustion

1. Review `resource_limits.json` values
2. Check `max_concurrent_*` settings
3. Monitor actual resource usage
4. Consider increasing limits or adding capacity

## See Also

- [Control Tower PROTOCOL.md](../PROTOCOL.md) - Overall Control Tower documentation
- [Control Tower Architecture](../ARCHITECTURE.md) - System architecture
- [Migration Guide](../../docs/MIGRATION_GUIDE.md) - Migration from City Hall
