#!/usr/bin/env python3
"""
Control Tower Slack Alerter

Sends alerts from Control Tower monitoring to Slack.

USAGE:
    from controltower.slack_alerter import SlackAlerter, register_slack_alerts

    # Register with AlertManager
    alerter = register_slack_alerts(alert_manager)

    # Or manually
    alerter = SlackAlerter()
    alert_manager.register_callback(alerter.send_alert)
"""

import json
import logging
from pathlib import Path
from typing import Optional

from postal.slack_channel import AlertSeverity as SlackSeverity
from postal.slack_channel import SlackChannel

# Load config
CONFIG_PATH = (
    Path.home() / ".autonomous" / "paradise-city" / "controltower" / "config" / "alert_rules.json"
)


def load_slack_config() -> dict:
    """Load Slack configuration from alert_rules.json."""
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            config = json.load(f)
            return config.get("notification_channels", {}).get("slack", {})
    return {}


class SlackAlerter:
    """
    Sends Control Tower alerts to Slack.

    Respects severity filters from config.
    """

    def __init__(
        self,
        channel: Optional[str] = None,
        severities: Optional[list[str]] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.logger = logger or logging.getLogger("paradise.controltower.slack")
        self.slack = SlackChannel()

        # Load config
        config = load_slack_config()

        self.enabled = config.get("enabled", False) and self.slack.enabled
        self.channel = channel or config.get("channel", "#command-center")
        self.severities = set(severities or config.get("severities", ["critical"]))

        if self.enabled:
            self.logger.info(f"SlackAlerter enabled: {self.channel} ({self.severities})")
        else:
            self.logger.info("SlackAlerter disabled")

    def _map_severity(self, severity_str: str) -> SlackSeverity:
        """Map Control Tower AlertSeverity to Slack AlertSeverity."""
        mapping = {
            "info": SlackSeverity.INFO,
            "warning": SlackSeverity.WARNING,
            "error": SlackSeverity.ERROR,
            "critical": SlackSeverity.CRITICAL,
        }
        return mapping.get(severity_str.lower(), SlackSeverity.INFO)

    def should_alert(self, severity: str) -> bool:
        """Check if alert severity should be sent to Slack."""
        return self.enabled and severity.lower() in self.severities

    def send_alert(self, alert) -> Optional[str]:
        """
        Send an alert to Slack.

        Args:
            alert: Alert object from monitoring.py

        Returns:
            Message timestamp or None
        """
        severity_str = (
            alert.severity.value if hasattr(alert.severity, "value") else str(alert.severity)
        )

        if not self.should_alert(severity_str):
            return None

        try:
            slack_severity = self._map_severity(severity_str)

            context = {
                "Alert ID": alert.alert_id,
                "Metric": alert.metric_name,
                "Value": f"{alert.metric_value:.2f}",
                "Threshold": f"{alert.threshold:.2f}",
            }

            # Add any extra context from the alert
            if hasattr(alert, "context") and alert.context:
                context.update(alert.context)

            return self.slack.send_alert(
                channel=self.channel,
                message=alert.message,
                severity=slack_severity,
                source="Control Tower",
                context=context,
            )
        except Exception as e:
            self.logger.error(f"Failed to send Slack alert: {e}")
            return None

    def send_anomaly(self, anomaly) -> Optional[str]:
        """
        Send an anomaly detection to Slack.

        Args:
            anomaly: Anomaly object from monitoring.py

        Returns:
            Message timestamp or None
        """
        if not self.should_alert("warning"):  # Anomalies are warning level
            return None

        try:
            context = {
                "Anomaly ID": anomaly.anomaly_id,
                "Metric": anomaly.metric_name,
                "Observed": f"{anomaly.observed_value:.2f}",
                "Expected Range": f"{anomaly.expected_range[0]:.2f} - {anomaly.expected_range[1]:.2f}",
                "Deviation": f"{anomaly.deviation_sigma:.1f}σ",
            }

            return self.slack.send_alert(
                channel=self.channel,
                message=f"Anomaly detected in {anomaly.metric_name}",
                severity=SlackSeverity.WARNING,
                source="Control Tower / Anomaly Detector",
                context=context,
            )
        except Exception as e:
            self.logger.error(f"Failed to send anomaly to Slack: {e}")
            return None


def register_slack_alerts(alert_manager, anomaly_detector=None) -> SlackAlerter:
    """
    Register Slack alerting with Control Tower monitoring.

    Args:
        alert_manager: AlertManager instance
        anomaly_detector: Optional AnomalyDetector instance

    Returns:
        SlackAlerter instance
    """
    alerter = SlackAlerter()

    if alerter.enabled:
        alert_manager.register_callback(alerter.send_alert)

        # TODO: AnomalyDetector doesn't have callbacks yet
        # if anomaly_detector:
        #     anomaly_detector.register_callback(alerter.send_anomaly)

    return alerter


def main():
    """CLI for testing Slack alerter."""
    import argparse

    from .monitoring import Alert, AlertSeverity

    parser = argparse.ArgumentParser(description="Control Tower Slack Alerter")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status command
    subparsers.add_parser("status", help="Show alerter status")

    # test command
    test_parser = subparsers.add_parser("test", help="Send test alert")
    test_parser.add_argument(
        "--severity",
        choices=["info", "warning", "error", "critical"],
        default="warning",
        help="Alert severity",
    )

    args = parser.parse_args()

    alerter = SlackAlerter()

    if args.command == "status":
        print(f"Enabled: {alerter.enabled}")
        print(f"Channel: {alerter.channel}")
        print(f"Severities: {alerter.severities}")
        print(f"Slack connected: {alerter.slack.enabled}")

    elif args.command == "test":
        # Create test alert
        import time

        test_alert = Alert(
            alert_id=f"TEST-{int(time.time())}",
            severity=AlertSeverity(args.severity),
            message=f"Test alert from Control Tower ({args.severity})",
            metric_name="test_metric",
            metric_value=42.0,
            threshold=40.0,
            context={"test": True},
        )

        ts = alerter.send_alert(test_alert)
        if ts:
            print(f"Test alert sent: {ts}")
        else:
            print("Alert not sent (check severity filter or connection)")


if __name__ == "__main__":
    main()
