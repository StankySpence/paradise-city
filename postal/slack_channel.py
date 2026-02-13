#!/usr/bin/env python3
from __future__ import annotations
"""
Paradise City Slack Channel - Bidirectional Slack Integration

Provides Slack notifications for escalations, alerts, and human-in-the-loop
interactions.

USAGE:
    from postal.slack_channel import SlackChannel

    slack = SlackChannel()

    # Send alert
    slack.send_alert("#paradise-alerts", "Critical error in Factory", "critical")

    # Send escalation for approval
    response = slack.send_approval_request(
        channel="#paradise-approvals",
        title="Budget Increase Needed",
        description="Factory needs $50 more budget",
        context={"current": 100, "requested": 150}
    )

    # Check for responses (polling)
    responses = slack.poll_responses("#paradise-approvals")

ENVIRONMENT:
    SLACK_MCP_XOXP_TOKEN: User token with chat:write, channels:read, etc.

    Or load from ~/.secrets/MASTER_KEYS.env
"""

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional


class AlertSeverity(Enum):
    """Severity levels for alerts."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class SlackMessage:
    """A Slack message with metadata."""

    channel: str
    text: str
    blocks: list[dict] = field(default_factory=list)
    thread_ts: Optional[str] = None
    timestamp: Optional[str] = None

    def to_dict(self) -> dict:
        result = {
            "channel": self.channel,
            "text": self.text,
        }
        if self.blocks:
            result["blocks"] = self.blocks
        if self.thread_ts:
            result["thread_ts"] = self.thread_ts
        return result


class SlackChannel:
    """
    Slack integration for Paradise City.

    Handles alerts, escalations, and human-in-the-loop approvals.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        logger: Optional[logging.Logger] = None,
    ):
        """
        Initialize Slack channel.

        Args:
            token: Slack user token (xoxp-...). If not provided, loads from env.
            logger: Logger instance.
        """
        self.logger = logger or logging.getLogger("paradise.slack")
        self.token = token or self._load_token()
        self._client = None

        # Ensure we have a token
        if not self.token:
            self.logger.warning("No Slack token found. Slack integration disabled.")

    def _load_token(self) -> Optional[str]:
        """Load token from environment or secrets file."""
        # Try environment first
        token = os.environ.get("SLACK_MCP_XOXP_TOKEN")
        if token:
            return token

        # Try loading from secrets file
        secrets_file = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets_file.exists():
            for line in secrets_file.read_text().splitlines():
                if "SLACK_MCP_XOXP_TOKEN=" in line and not line.startswith("#"):
                    # Handle 'export VAR=value' format
                    if "=" in line:
                        value = line.split("=", 1)[1].strip()
                        # Strip quotes
                        if value.startswith('"') and value.endswith('"'):
                            value = value[1:-1]
                        elif value.startswith("'") and value.endswith("'"):
                            value = value[1:-1]
                        return value

        return None

    @property
    def client(self):
        """Lazy-load Slack WebClient."""
        if self._client is None:
            if not self.token:
                raise RuntimeError("Slack token not configured")

            from slack_sdk import WebClient

            self._client = WebClient(token=self.token)

        return self._client

    @property
    def enabled(self) -> bool:
        """Check if Slack is enabled (token available)."""
        return self.token is not None

    def _severity_emoji(self, severity: AlertSeverity) -> str:
        """Get emoji for severity level."""
        emojis = {
            AlertSeverity.INFO: ":information_source:",
            AlertSeverity.WARNING: ":warning:",
            AlertSeverity.ERROR: ":x:",
            AlertSeverity.CRITICAL: ":rotating_light:",
        }
        return emojis.get(severity, ":bell:")

    def _severity_color(self, severity: AlertSeverity) -> str:
        """Get color for severity level."""
        colors = {
            AlertSeverity.INFO: "#36a64f",  # Green
            AlertSeverity.WARNING: "#daa038",  # Yellow/Orange
            AlertSeverity.ERROR: "#cc0000",  # Red
            AlertSeverity.CRITICAL: "#7d0000",  # Dark Red
        }
        return colors.get(severity, "#808080")

    def send_message(
        self,
        channel: str,
        text: str,
        blocks: Optional[list[dict]] = None,
        thread_ts: Optional[str] = None,
    ) -> Optional[str]:
        """
        Send a message to Slack.

        Args:
            channel: Channel name or ID (e.g., "#paradise-alerts" or "C12345")
            text: Fallback text for notifications
            blocks: Block Kit blocks for rich formatting
            thread_ts: Thread timestamp to reply to

        Returns:
            Message timestamp (ts) or None if failed
        """
        if not self.enabled:
            self.logger.warning("Slack not enabled, skipping message")
            return None

        try:
            result = self.client.chat_postMessage(
                channel=channel,
                text=text,
                blocks=blocks,
                thread_ts=thread_ts,
            )

            if result["ok"]:
                return result["ts"]
            else:
                self.logger.error(f"Slack error: {result.get('error')}")
                return None

        except Exception as e:
            self.logger.error(f"Failed to send Slack message: {e}")
            return None

    def send_alert(
        self,
        channel: str,
        message: str,
        severity: str | AlertSeverity = AlertSeverity.INFO,
        source: str = "Paradise City",
        context: Optional[dict] = None,
    ) -> Optional[str]:
        """
        Send an alert to Slack with severity formatting.

        Args:
            channel: Destination channel
            message: Alert message
            severity: Alert severity (info, warning, error, critical)
            source: Source building/system
            context: Additional context data

        Returns:
            Message timestamp or None
        """
        if isinstance(severity, str):
            severity = AlertSeverity(severity)

        emoji = self._severity_emoji(severity)

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{emoji} {severity.value.upper()} Alert",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": message,
                },
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Source:* {source} | *Time:* {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
                    }
                ],
            },
        ]

        if context:
            context_text = "\n".join(f"• *{k}:* {v}" for k, v in context.items())
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*Context:*\n{context_text}",
                    },
                }
            )

        return self.send_message(
            channel=channel,
            text=f"[{severity.value.upper()}] {source}: {message}",
            blocks=blocks,
        )

    def send_approval_request(
        self,
        channel: str,
        title: str,
        description: str,
        escalation_id: str,
        urgency: str = "normal",
        context: Optional[dict] = None,
        timeout_at: Optional[datetime] = None,
    ) -> Optional[str]:
        """
        Send an approval request with interactive buttons.

        Args:
            channel: Destination channel
            title: Request title
            description: Detailed description
            escalation_id: ID for tracking
            urgency: Urgency level
            context: Additional context
            timeout_at: When this request times out

        Returns:
            Message timestamp or None
        """
        urgency_emoji = {
            "low": ":white_circle:",
            "normal": ":large_blue_circle:",
            "high": ":orange_circle:",
            "critical": ":red_circle:",
        }
        emoji = urgency_emoji.get(urgency, ":bell:")

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{emoji} Approval Request: {title}",
                    "emoji": True,
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": description,
                },
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"*ID:* `{escalation_id}` | *Urgency:* {urgency}",
                    }
                ],
            },
        ]

        if context:
            context_text = "\n".join(f"• *{k}:* {v}" for k, v in context.items())
            blocks.append(
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*Details:*\n{context_text}",
                    },
                }
            )

        if timeout_at:
            blocks.append(
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f":clock1: *Timeout:* {timeout_at.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                        }
                    ],
                }
            )

        # Add interactive buttons
        blocks.append(
            {
                "type": "actions",
                "block_id": f"approval_{escalation_id}",
                "elements": [
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": ":white_check_mark: Approve",
                            "emoji": True,
                        },
                        "style": "primary",
                        "action_id": f"approve_{escalation_id}",
                        "value": json.dumps({"action": "approve", "id": escalation_id}),
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": ":x: Deny", "emoji": True},
                        "style": "danger",
                        "action_id": f"deny_{escalation_id}",
                        "value": json.dumps({"action": "deny", "id": escalation_id}),
                    },
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": ":speech_balloon: Comment",
                            "emoji": True,
                        },
                        "action_id": f"comment_{escalation_id}",
                        "value": json.dumps({"action": "comment", "id": escalation_id}),
                    },
                ],
            }
        )

        return self.send_message(
            channel=channel,
            text=f"[{urgency.upper()}] Approval needed: {title}",
            blocks=blocks,
        )

    def send_status_update(
        self,
        channel: str,
        title: str,
        status: str,
        details: Optional[dict] = None,
        thread_ts: Optional[str] = None,
    ) -> Optional[str]:
        """
        Send a status update (for tickets, directives, etc.).

        Args:
            channel: Destination channel
            title: Update title
            status: Current status
            details: Additional details
            thread_ts: Thread to reply to

        Returns:
            Message timestamp or None
        """
        status_emoji = {
            "pending": ":hourglass_flowing_sand:",
            "in_progress": ":arrow_forward:",
            "completed": ":white_check_mark:",
            "failed": ":x:",
            "blocked": ":no_entry:",
        }
        emoji = status_emoji.get(status.lower(), ":information_source:")

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{emoji} *{title}*\nStatus: `{status}`",
                },
            },
        ]

        if details:
            details_text = "\n".join(f"• {k}: {v}" for k, v in details.items())
            blocks.append(
                {"type": "context", "elements": [{"type": "mrkdwn", "text": details_text}]}
            )

        return self.send_message(
            channel=channel,
            text=f"{title}: {status}",
            blocks=blocks,
            thread_ts=thread_ts,
        )

    def list_channels(self) -> list[dict]:
        """
        List available Slack channels.

        Returns:
            List of channel info dicts
        """
        if not self.enabled:
            return []

        try:
            result = self.client.conversations_list(types="public_channel,private_channel")
            if result["ok"]:
                return [{"id": c["id"], "name": c["name"]} for c in result["channels"]]
            return []
        except Exception as e:
            self.logger.error(f"Failed to list channels: {e}")
            return []

    def get_channel_history(
        self,
        channel: str,
        limit: int = 10,
        oldest: Optional[str] = None,
    ) -> list[dict]:
        """
        Get recent messages from a channel.

        Args:
            channel: Channel ID or name
            limit: Number of messages to retrieve
            oldest: Only get messages after this timestamp

        Returns:
            List of messages
        """
        if not self.enabled:
            return []

        try:
            result = self.client.conversations_history(
                channel=channel,
                limit=limit,
                oldest=oldest,
            )
            if result["ok"]:
                return result["messages"]
            return []
        except Exception as e:
            self.logger.error(f"Failed to get history: {e}")
            return []

    def test_connection(self) -> dict:
        """
        Test Slack connection.

        Returns:
            Dict with connection status and user info
        """
        if not self.enabled:
            return {"ok": False, "error": "Token not configured"}

        try:
            result = self.client.auth_test()
            return {
                "ok": result["ok"],
                "user": result.get("user"),
                "team": result.get("team"),
                "url": result.get("url"),
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}


# Singleton for convenience
_default_channel: Optional[SlackChannel] = None


def get_slack_channel() -> SlackChannel:
    """Get default SlackChannel instance."""
    global _default_channel
    if _default_channel is None:
        _default_channel = SlackChannel()
    return _default_channel


def main():
    """CLI for testing Slack channel."""
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Slack Channel")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # test command
    subparsers.add_parser("test", help="Test Slack connection")

    # channels command
    subparsers.add_parser("channels", help="List available channels")

    # alert command
    alert_parser = subparsers.add_parser("alert", help="Send an alert")
    alert_parser.add_argument("channel", help="Destination channel")
    alert_parser.add_argument("message", help="Alert message")
    alert_parser.add_argument(
        "--severity",
        choices=["info", "warning", "error", "critical"],
        default="info",
        help="Alert severity",
    )
    alert_parser.add_argument("--source", default="CLI", help="Alert source")

    # message command
    msg_parser = subparsers.add_parser("message", help="Send a message")
    msg_parser.add_argument("channel", help="Destination channel")
    msg_parser.add_argument("text", help="Message text")

    args = parser.parse_args()
    slack = SlackChannel()

    if args.command == "test":
        result = slack.test_connection()
        if result["ok"]:
            print(f"Connected as: {result.get('user')} @ {result.get('team')}")
        else:
            print(f"Connection failed: {result.get('error')}")

    elif args.command == "channels":
        channels = slack.list_channels()
        if channels:
            print("Available channels:")
            for ch in channels:
                print(f"  #{ch['name']} ({ch['id']})")
        else:
            print("No channels found (or not connected)")

    elif args.command == "alert":
        ts = slack.send_alert(
            channel=args.channel,
            message=args.message,
            severity=args.severity,
            source=args.source,
        )
        if ts:
            print(f"Alert sent: {ts}")
        else:
            print("Failed to send alert")

    elif args.command == "message":
        ts = slack.send_message(channel=args.channel, text=args.text)
        if ts:
            print(f"Message sent: {ts}")
        else:
            print("Failed to send message")


if __name__ == "__main__":
    main()
