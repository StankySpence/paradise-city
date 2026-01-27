#!/usr/bin/env python3
"""
Control Tower Monitoring Integration

Integrates monitoring with Control Tower components (escalation, directives, etc.)
"""

import json
from pathlib import Path

from controltower.monitoring import Alert, AlertSeverity, get_monitor

# Configuration
CONTROLTOWER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
ALERT_RULES_PATH = Path(__file__).parent / "config" / "alert_rules.json"


def load_alert_rules() -> dict:
    """Load alert rules from configuration."""
    if not ALERT_RULES_PATH.exists():
        return {}

    with open(ALERT_RULES_PATH, "r") as f:
        return json.load(f)


def setup_escalation_monitoring():
    """Setup monitoring for escalation events."""
    monitor = get_monitor()
    rules = load_alert_rules()

    # Configure thresholds from alert rules
    escalation_rules = rules.get("escalation_alerts", {}).get("rules", [])

    for rule in escalation_rules:
        metric_name = rule["metric"]
        thresholds = rule["thresholds"]

        for severity_str, value in thresholds.items():
            severity = AlertSeverity[severity_str.upper()]
            monitor.alerts.set_threshold(metric_name, severity, value)

    # Register escalation-specific callback
    def escalation_alert_handler(alert: Alert):
        """Handle escalation-related alerts."""
        if "escalation" in alert.metric_name.lower():
            # Log to escalation-specific file
            escalation_alert_log = CONTROLTOWER_ROOT / "escalation_alerts.jsonl"
            with open(escalation_alert_log, "a") as f:
                f.write(json.dumps(alert.to_dict()) + "\n")

            # If critical, could trigger additional actions
            if alert.severity == AlertSeverity.CRITICAL:
                print(f"🚨 CRITICAL ESCALATION ALERT: {alert.message}")
                # Could send notifications, page on-call, etc.

    monitor.alerts.register_callback(escalation_alert_handler)


def setup_performance_monitoring():
    """Setup monitoring for performance metrics."""
    monitor = get_monitor()
    rules = load_alert_rules()

    # Configure thresholds from alert rules
    performance_rules = rules.get("performance_alerts", {}).get("rules", [])

    for rule in performance_rules:
        metric_name = rule["metric"]
        thresholds = rule["thresholds"]

        for severity_str, value in thresholds.items():
            severity = AlertSeverity[severity_str.upper()]
            monitor.alerts.set_threshold(metric_name, severity, value)


def setup_quality_monitoring():
    """Setup monitoring for quality metrics."""
    monitor = get_monitor()
    rules = load_alert_rules()

    # Configure thresholds from alert rules
    quality_rules = rules.get("quality_alerts", {}).get("rules", [])

    for rule in quality_rules:
        metric_name = rule["metric"]
        thresholds = rule["thresholds"]
        # Note: inverted flag exists in config for metrics where lower is worse
        # TODO: Implement inverted threshold logic when needed

        for severity_str, value in thresholds.items():
            severity = AlertSeverity[severity_str.upper()]
            monitor.alerts.set_threshold(metric_name, severity, value)


def setup_slack_alerting():
    """Setup Slack alerting for Control Tower."""
    try:
        from controltower.slack_alerter import register_slack_alerts

        monitor = get_monitor()
        alerter = register_slack_alerts(monitor.alerts)
        if alerter.enabled:
            print(f"📱 Slack alerting enabled: {alerter.channel}")
    except ImportError as e:
        print(f"⚠️ Slack alerting not available: {e}")
    except Exception as e:
        print(f"⚠️ Slack alerting setup failed: {e}")


def initialize_monitoring():
    """Initialize all monitoring systems."""
    setup_escalation_monitoring()
    setup_performance_monitoring()
    setup_quality_monitoring()
    setup_slack_alerting()

    print("✅ Control Tower monitoring initialized")


# Auto-initialize when imported
initialize_monitoring()
