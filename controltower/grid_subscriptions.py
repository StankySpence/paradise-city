#!/usr/bin/env python3
"""
Grid Subscriptions - Event Handlers for Critical Grid Events

Subscribes to critical events on the Grid and routes them to appropriate
handlers (logging, Slack alerts, metrics tracking).

USAGE:
    from controltower.grid_subscriptions import register_subscriptions

    # Register all subscriptions with the Grid
    register_subscriptions()

    # Or import and use as module-level decorator side effect
    import controltower.grid_subscriptions  # Auto-registers on import
"""

import logging
from collections import defaultdict
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

from controltower.grid import GridEvent, get_grid, subscribe

# Lazy imports for optional dependencies
if TYPE_CHECKING:
    from postal.slack_bots import BotRegistry
    from postal.slack_channel import SlackChannel

# Logger for grid events
logger = logging.getLogger("paradise.grid.subscriptions")

# Metrics tracking
_metrics = defaultdict(int)
_last_heartbeat: dict[str, datetime] = {}


# Fallback severity enum if postal not available
class AlertSeverity(Enum):
    """Severity levels for alerts (fallback if postal unavailable)."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


# =============================================================================
# Helper Functions
# =============================================================================


def _get_slack() -> Optional[Any]:
    """Get SlackChannel singleton (None if unavailable)."""
    try:
        from postal.slack_channel import get_slack_channel

        return get_slack_channel()
    except ImportError:
        logger.debug("Slack integration not available (slack_sdk not installed)")
        return None


def _get_bot_registry() -> Optional[Any]:
    """Get BotRegistry singleton (None if unavailable)."""
    try:
        from postal.slack_bots import get_registry

        return get_registry()
    except ImportError:
        logger.debug("Bot registry not available (slack_sdk not installed)")
        return None


def _send_slack_alert(
    message: str,
    severity: AlertSeverity = AlertSeverity.WARNING,
    source: str = "Grid",
    context: Optional[dict] = None,
    channel: str = "#control-tower",
) -> Optional[str]:
    """Send alert to Slack via SlackChannel."""
    slack = _get_slack()
    if slack is None:
        logger.debug(f"Slack not available, skipping alert: {message}")
        return None
    if not slack.enabled:
        logger.warning(f"Slack not enabled, skipping alert: {message}")
        return None

    # Get severity from postal if available, else use local enum
    try:
        from postal.slack_channel import AlertSeverity as SlackSeverity

        slack_severity = SlackSeverity(severity.value)
    except ImportError:
        slack_severity = severity

    return slack.send_alert(
        channel=channel,
        message=message,
        severity=slack_severity,
        source=source,
        context=context,
    )


def _send_building_message(
    building: str,
    message: str,
    channel: Optional[str] = None,
) -> Optional[str]:
    """Send message as a building's bot."""
    registry = _get_bot_registry()
    if registry is None:
        logger.debug(f"Bot registry not available, skipping message: {message}")
        return None
    bot = registry.get_bot(building)
    if bot:
        target_channel = channel or bot.default_channel
        return registry.send(building, target_channel, message)
    return None


# =============================================================================
# Event Handlers
# =============================================================================


@subscribe("radar.issues.detected")
async def handle_radar_issues(event: GridEvent):
    """
    Handle radar issue detection events.

    Sends Slack alert based on issue count and severity.
    """
    data = event.data
    issue_count = data.get("issue_count", 0)
    issues = data.get("issues", [])

    _metrics["radar_issues_total"] += issue_count

    if issue_count == 0:
        logger.info("Radar scan completed: no issues detected")
        return

    # Determine severity based on issue count
    if issue_count >= 5:
        severity = AlertSeverity.ERROR
    elif issue_count >= 2:
        severity = AlertSeverity.WARNING
    else:
        severity = AlertSeverity.INFO

    # Build context from issues
    context = {
        "Issue Count": str(issue_count),
        "Scan Time": event.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
    }

    # Add first few issues to context
    for i, issue in enumerate(issues[:3]):
        issue_type = issue.get("type", "unknown")
        issue_desc = issue.get("description", "No description")
        context[f"Issue {i + 1}"] = f"{issue_type}: {issue_desc}"

    if len(issues) > 3:
        context["...and more"] = f"{len(issues) - 3} additional issues"

    logger.warning(f"Radar detected {issue_count} issues")
    _send_slack_alert(
        message=f"Radar detected {issue_count} issue(s)",
        severity=severity,
        source="Radar",
        context=context,
    )


@subscribe("repairshop.case.resolved")
async def handle_case_resolved(event: GridEvent):
    """
    Handle repair shop case resolution events.

    Logs resolution and optionally notifies Slack for significant cases.
    """
    data = event.data
    case_id = data.get("case_id", "unknown")
    resolution = data.get("resolution", "unknown")
    duration_secs = data.get("duration_seconds", 0)

    _metrics["cases_resolved"] += 1

    logger.info(
        f"Repair case resolved: {case_id} - {resolution} (duration: {duration_secs}s)"
    )

    # Notify Slack for cases that took a long time or had interesting resolutions
    if duration_secs > 300 or resolution in ("escalated_then_fixed", "required_human"):
        context = {
            "Case ID": case_id,
            "Resolution": resolution,
            "Duration": f"{duration_secs}s",
        }
        if "details" in data:
            context["Details"] = str(data["details"])[:100]

        _send_building_message(
            building="repairshop",
            message=f"Case `{case_id}` resolved: {resolution}",
        )


@subscribe("repairshop.case.escalated")
async def handle_case_escalated(event: GridEvent):
    """
    Handle repair shop escalation events.

    Always sends Slack alert for escalations - these need human attention.
    """
    data = event.data
    case_id = data.get("case_id", "unknown")
    reason = data.get("reason", "unknown")
    attempts = data.get("attempts", 0)

    _metrics["cases_escalated"] += 1

    logger.error(f"Repair case escalated: {case_id} - {reason} (attempts: {attempts})")

    context = {
        "Case ID": case_id,
        "Reason": reason,
        "Attempts": str(attempts),
    }

    if "original_error" in data:
        context["Original Error"] = str(data["original_error"])[:150]

    if "suggested_action" in data:
        context["Suggested Action"] = data["suggested_action"]

    _send_slack_alert(
        message=f"Repair Shop escalation: Case `{case_id}` requires human intervention",
        severity=AlertSeverity.ERROR,
        source="Repair Shop",
        context=context,
    )


@subscribe("timekeeper.task_completed")
async def handle_task_completed(event: GridEvent):
    """
    Handle TimeKeeper task completion events.

    Logs task metrics for tracking and analysis.
    """
    data = event.data
    task_id = data.get("task_id", "unknown")
    agent_id = data.get("agent_id", "unknown")
    duration_ms = data.get("duration_ms", 0)
    status = data.get("status", "completed")

    _metrics["tasks_completed"] += 1
    _metrics["total_task_duration_ms"] += duration_ms

    logger.info(
        f"Task completed: {task_id} by {agent_id} in {duration_ms}ms (status: {status})"
    )

    # Track slow tasks (> 60 seconds)
    if duration_ms > 60_000:
        _metrics["slow_tasks"] += 1
        logger.warning(f"Slow task detected: {task_id} took {duration_ms / 1000:.1f}s")


@subscribe("factory.daemon.heartbeat")
async def handle_factory_heartbeat(event: GridEvent):
    """
    Handle Factory daemon heartbeat events.

    Tracks daemon health for monitoring.
    """
    data = event.data
    daemon_id = data.get("daemon_id", "factory")

    _last_heartbeat[daemon_id] = event.timestamp
    _metrics["heartbeats_received"] += 1

    logger.debug(f"Factory heartbeat received from {daemon_id}")


@subscribe("factory.daemon.started")
async def handle_factory_started(event: GridEvent):
    """Handle Factory daemon start events."""
    data = event.data
    daemon_id = data.get("daemon_id", "factory")

    logger.info(f"Factory daemon started: {daemon_id}")
    _metrics["daemon_starts"] += 1

    _send_building_message(
        building="factory",
        message=f"Factory daemon `{daemon_id}` started",
    )


@subscribe("factory.daemon.stopped")
async def handle_factory_stopped(event: GridEvent):
    """Handle Factory daemon stop events."""
    data = event.data
    daemon_id = data.get("daemon_id", "factory")
    reason = data.get("reason", "unknown")

    logger.info(f"Factory daemon stopped: {daemon_id} - {reason}")
    _metrics["daemon_stops"] += 1

    # Alert if unexpected stop
    if reason not in ("shutdown", "test_complete", "manual"):
        _send_slack_alert(
            message=f"Factory daemon `{daemon_id}` stopped unexpectedly",
            severity=AlertSeverity.WARNING,
            source="Factory",
            context={"Daemon ID": daemon_id, "Reason": reason},
        )


@subscribe("factory.ticket.created")
async def handle_ticket_created(event: GridEvent):
    """Handle ticket creation events."""
    data = event.data
    ticket_id = data.get("ticket_id", "unknown")
    priority = data.get("priority", "P2")

    _metrics["tickets_created"] += 1

    logger.info(f"Ticket created: {ticket_id} (priority: {priority})")

    # Alert for high-priority tickets
    if priority in ("P0", "P1"):
        _send_building_message(
            building="factory",
            message=f"High-priority ticket created: `{ticket_id}` ({priority})",
        )


@subscribe("factory.ticket.completed")
async def handle_ticket_completed(event: GridEvent):
    """Handle ticket completion events."""
    data = event.data
    ticket_id = data.get("ticket_id", "unknown")
    status = data.get("status", "completed")

    _metrics["tickets_completed"] += 1

    logger.info(f"Ticket completed: {ticket_id} (status: {status})")


@subscribe("controltower.budget.warning")
async def handle_budget_warning(event: GridEvent):
    """Handle budget warning events from Governor."""
    data = event.data
    budget_type = data.get("type", "unknown")
    current = data.get("current", 0)
    limit = data.get("limit", 0)
    percent = (current / limit * 100) if limit > 0 else 0

    _metrics["budget_warnings"] += 1

    logger.warning(f"Budget warning: {budget_type} at {percent:.1f}%")

    _send_slack_alert(
        message=f"Budget warning: {budget_type} at {percent:.1f}% of limit",
        severity=AlertSeverity.WARNING,
        source="Governor",
        context={
            "Type": budget_type,
            "Current": f"${current:.2f}",
            "Limit": f"${limit:.2f}",
            "Percent": f"{percent:.1f}%",
        },
    )


@subscribe("controltower.budget.exhausted")
async def handle_budget_exhausted(event: GridEvent):
    """Handle budget exhausted events from Governor."""
    data = event.data
    budget_type = data.get("type", "unknown")

    _metrics["budget_exhausted"] += 1

    logger.error(f"Budget exhausted: {budget_type}")

    _send_slack_alert(
        message=f"Budget EXHAUSTED: {budget_type} - work will be paused",
        severity=AlertSeverity.CRITICAL,
        source="Governor",
        context={"Type": budget_type},
    )


@subscribe("controltower.directive.issued")
async def handle_directive_issued(event: GridEvent):
    """Handle new directive events."""
    data = event.data
    directive_id = data.get("directive_id", "unknown")
    priority = data.get("priority", "P2")

    _metrics["directives_issued"] += 1

    logger.info(f"Directive issued: {directive_id} (priority: {priority})")


@subscribe("testtrack.test.failed")
async def handle_test_failed(event: GridEvent):
    """Handle test failure events."""
    data = event.data
    test_id = data.get("test_id", "unknown")
    test_name = data.get("test_name", "unknown")
    error = data.get("error", "")

    _metrics["tests_failed"] += 1

    logger.error(f"Test failed: {test_name} ({test_id})")

    _send_building_message(
        building="testtrack",
        message=f"Test failed: `{test_name}`\n```{error[:200]}```",
    )


# =============================================================================
# Registration and Metrics
# =============================================================================


_registered = False


def register_subscriptions():
    """
    Register all Grid event subscriptions.

    Safe to call multiple times - only registers once.
    """
    global _registered
    if _registered:
        return

    # The @subscribe decorators already registered handlers with the Grid
    # This function just marks registration complete and logs
    _registered = True
    logger.info("Grid subscriptions registered")


def get_subscription_metrics() -> dict:
    """Get metrics from subscription handlers."""
    return {
        "events": dict(_metrics),
        "last_heartbeats": {
            k: v.isoformat() for k, v in _last_heartbeat.items()
        },
        "registered": _registered,
    }


def get_daemon_health() -> dict[str, bool]:
    """
    Check health of monitored daemons based on heartbeats.

    Returns dict of daemon_id -> healthy (True if heartbeat within 5 minutes).
    """
    from datetime import timedelta

    now = datetime.now()
    max_age = timedelta(minutes=5)

    return {
        daemon_id: (now - last_beat) < max_age
        for daemon_id, last_beat in _last_heartbeat.items()
    }


# =============================================================================
# CLI
# =============================================================================


def main():
    """CLI for grid subscriptions."""
    import argparse

    parser = argparse.ArgumentParser(description="Grid Subscriptions")
    parser.add_argument(
        "command",
        choices=["status", "metrics", "health"],
        help="Command to run",
    )

    args = parser.parse_args()

    if args.command == "status":
        register_subscriptions()
        grid = get_grid()
        print("Grid Subscription Status")
        print("-" * 40)
        print(f"Registered: {_registered}")
        print(f"\nHandlers by pattern:")
        for pattern, count in grid.handlers().items():
            print(f"  {pattern}: {count} handler(s)")

    elif args.command == "metrics":
        print("Subscription Metrics")
        print("-" * 40)
        metrics = get_subscription_metrics()
        for key, value in metrics["events"].items():
            print(f"  {key}: {value}")
        print(f"\nLast Heartbeats:")
        for daemon, ts in metrics["last_heartbeats"].items():
            print(f"  {daemon}: {ts}")

    elif args.command == "health":
        health = get_daemon_health()
        print("Daemon Health")
        print("-" * 40)
        if not health:
            print("  No heartbeats received yet")
        for daemon, healthy in health.items():
            status = "healthy" if healthy else "STALE"
            print(f"  {daemon}: {status}")


if __name__ == "__main__":
    main()
