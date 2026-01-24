# Control Tower Monitoring System

Comprehensive monitoring, alerting, and metrics tracking for Control Tower operations.

## Overview

The Control Tower monitoring system provides:

- **Metrics Collection**: Track all key operational metrics
- **Alerting**: Threshold-based alerts for critical conditions
- **Anomaly Detection**: Statistical detection of unusual patterns
- **Dashboard**: Real-time visualization of system health
- **Success Tracking**: Detailed success and quality metrics

## Components

### 1. Monitoring Core (`monitoring.py`)

The main monitoring system that collects metrics, manages alerts, and detects anomalies.

```python
from controltower.monitoring import get_monitor

monitor = get_monitor()

# Record metrics
monitor.record_directive_issued("DIR-001")
monitor.record_plan_created("PLAN-001", iterations=3)
monitor.record_escalation("TICKET-001", reason="time_exceeded")

# Get success metrics
metrics = monitor.get_success_metrics(window_hours=24)
print(f"Success rate: {metrics['success_rate']:.1%}")
```

### 2. Dashboard (`dashboard.py`)

Real-time monitoring dashboard with visual indicators.

```bash
# Show dashboard once
python -m controltower.dashboard

# Auto-refresh every 30 seconds
python -m controltower.dashboard --refresh 30

# Compact one-line view
python -m controltower.dashboard --compact
```

### 3. Anomaly Monitor (`anomaly_monitor.py`)

Continuous monitoring for statistical anomalies.

```bash
# Check for anomalies once
python -m controltower.anomaly_monitor check

# Continuous monitoring (every 60 seconds)
python -m controltower.anomaly_monitor monitor --interval 60

# Analyze anomaly patterns
python -m controltower.anomaly_monitor analyze

# Generate anomaly report
python -m controltower.anomaly_monitor report --hours 24
```

### 4. Success Tracker (`success_tracker.py`)

Detailed success metrics and quality scoring.

```bash
# Full success report
python -m controltower.success_tracker report --hours 24

# Success rate only
python -m controltower.success_tracker success --hours 24

# Escalation metrics
python -m controltower.success_tracker escalation --hours 24

# Performance metrics
python -m controltower.success_tracker performance --hours 24

# Quality score
python -m controltower.success_tracker quality --hours 24

# Trends over time
python -m controltower.success_tracker trends --days 7
```

## Metrics Tracked

### Directive Metrics
- `directives_issued`: Number of directives issued
- `directives_completed`: Number of directives completed
- `directives_failed`: Number of failed directives
- `directive_success_rate`: Success rate (0-1)
- `directive_failure_rate`: Failure rate (0-1)

### Planning Metrics
- `plan_iteration_count`: Number of iterations per plan
- `plan_generation_time_ms`: Time to generate a plan
- `active_directives`: Current number of active directives

### Routing Metrics
- `routing_time_ms`: Time to make routing decisions

### Escalation Metrics
- `escalations`: Number of escalations
- `escalation_rate`: Escalation rate (0-1)
- `escalation_resolution_time_minutes`: Time to resolve escalations

### Execution Metrics
- `kitchen_execution_time_minutes`: Kitchen execution time
- `kitchen_queue_depth`: Number of items in Kitchen queue

## Alert Thresholds

Default alert thresholds (configurable in `config/alert_rules.json`):

### Escalation Alerts
- **Warning**: 10% escalation rate
- **Error**: 25% escalation rate
- **Critical**: 50% escalation rate

### Performance Alerts
- **Routing Time**:
  - Warning: 1000ms
  - Error: 2000ms
  - Critical: 5000ms

- **Plan Generation**:
  - Warning: 5000ms
  - Error: 10000ms
  - Critical: 30000ms

- **Plan Iterations**:
  - Warning: 4 iterations
  - Error: 5 iterations
  - Critical: 6 iterations

### Quality Alerts
- **Success Rate** (inverted):
  - Warning: < 80%
  - Error: < 70%
  - Critical: < 50%

- **Failure Rate**:
  - Warning: > 5%
  - Error: > 15%
  - Critical: > 30%

## Anomaly Detection

The system uses statistical analysis to detect anomalies:

- **Baseline**: Last 100 samples
- **Threshold**: 3 standard deviations (3σ)
- **Method**: Z-score calculation

Anomalies are automatically logged and can trigger alerts.

## Quality Scoring

Quality score (0-100) is calculated from:

- **Success Rate** (40%): Directive success rate
- **Escalation Rate** (30%): Lower is better
- **Performance** (30%): Plan iterations and routing time

### Quality Grades
- **A**: 90-100 (Excellent)
- **B**: 80-89 (Good)
- **C**: 70-79 (Acceptable)
- **D**: 60-69 (Needs Improvement)
- **F**: 0-59 (Poor)

## Integration

### With Directives

```python
from controltower.monitoring import get_monitor

monitor = get_monitor()

# When issuing a directive
monitor.record_directive_issued(directive_id)

# When directive completes
monitor.record_directive_completed(directive_id, success=True)
```

### With Planner

```python
from controltower.monitoring import get_monitor
import time

monitor = get_monitor()

# Time plan generation
start = time.perf_counter()
plan = create_plan(directive)
duration_ms = (time.perf_counter() - start) * 1000

monitor.record_plan_created(plan.id, iterations=plan.current_iteration)
monitor.record_plan_generation_time(plan.id, duration_ms)
```

### With Router

```python
from controltower.monitoring import get_monitor
import time

monitor = get_monitor()

# Time routing decision
start = time.perf_counter()
decision = router.route_work(description, context)
duration_ms = (time.perf_counter() - start) * 1000

monitor.record_routing_decision(work_id, decision.primary_building, duration_ms)
```

### With Escalation

```python
from controltower.monitoring import get_monitor

monitor = get_monitor()

# When escalation occurs
monitor.record_escalation(ticket_id, reason="time_exceeded")
```

## Configuration

### Alert Rules (`config/alert_rules.json`)

Customize alert thresholds and notification channels:

```json
{
  "escalation_alerts": {
    "rules": [
      {
        "name": "high_escalation_rate",
        "metric": "escalation_rate",
        "thresholds": {
          "warning": 0.10,
          "error": 0.25,
          "critical": 0.50
        }
      }
    ]
  },
  "notification_channels": {
    "console": {
      "enabled": true,
      "severities": ["warning", "error", "critical"]
    },
    "log_file": {
      "enabled": true,
      "severities": ["warning", "error", "critical"]
    }
  }
}
```

## Data Storage

### Metrics Database
- **Location**: `~/.autonomous/paradise-city/controltower/metrics.db`
- **Format**: SQLite
- **Retention**: Unlimited (manual cleanup required)

### Alert Log
- **Location**: `~/.autonomous/paradise-city/controltower/alerts.jsonl`
- **Format**: JSON Lines
- **Retention**: Unlimited (manual cleanup required)

### Anomaly Log
- **Location**: `~/.autonomous/paradise-city/controltower/anomalies.jsonl`
- **Format**: JSON Lines
- **Retention**: Unlimited (manual cleanup required)

## Best Practices

1. **Monitor Regularly**: Check the dashboard daily
2. **Review Alerts**: Investigate all critical alerts immediately
3. **Track Trends**: Use the trends command to spot patterns
4. **Adjust Thresholds**: Tune alert thresholds based on your workload
5. **Clean Up Data**: Periodically archive old metrics and logs
6. **Investigate Anomalies**: Don't ignore anomaly detections
7. **Track Quality**: Aim for quality score > 80 (Grade B or better)

## Troubleshooting

### No Metrics Showing

Check that monitoring is initialized:

```python
from controltower.monitoring_integration import initialize_monitoring
initialize_monitoring()
```

### Alerts Not Triggering

Verify thresholds are configured:

```python
from controltower.monitoring import get_monitor

monitor = get_monitor()
print(monitor.alerts.thresholds)
```

### Database Errors

Check database file permissions:

```bash
ls -la ~/.autonomous/paradise-city/controltower/metrics.db
```

## Examples

### Complete Monitoring Setup

```python
from controltower.monitoring import get_monitor
from controltower.monitoring_integration import initialize_monitoring

# Initialize monitoring
initialize_monitoring()

# Get monitor instance
monitor = get_monitor()

# Record some metrics
monitor.record_directive_issued("DIR-001")
monitor.record_plan_created("PLAN-001", iterations=3)
monitor.record_plan_generation_time("PLAN-001", 2500)
monitor.record_routing_decision("WORK-001", "kitchen", 150)

# Check success metrics
metrics = monitor.get_success_metrics(window_hours=24)
print(f"Success rate: {metrics['success_rate']:.1%}")
print(f"Escalation rate: {metrics['escalation_rate']:.1%}")

# Get dashboard data
dashboard = monitor.get_dashboard_data()
print(f"Recent alerts: {len(dashboard['recent_alerts'])}")
print(f"Recent anomalies: {len(dashboard['recent_anomalies'])}")
```

### Custom Alert Callback

```python
from controltower.monitoring import get_monitor, Alert, AlertSeverity

def custom_alert_handler(alert: Alert):
    """Custom handler for critical alerts."""
    if alert.severity == AlertSeverity.CRITICAL:
        # Send notification, page on-call, etc.
        print(f"CRITICAL ALERT: {alert.message}")
        # send_email(alert)
        # send_slack_message(alert)

monitor = get_monitor()
monitor.alerts.register_callback(custom_alert_handler)
```

## See Also

- [Control Tower Architecture](ARCHITECTURE.md)
- [Control Tower API](API.md)
- [Troubleshooting Guide](TROUBLESHOOTING.md)
