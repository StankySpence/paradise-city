#!/usr/bin/env python3
from __future__ import annotations
"""
Postal Grid Bridge — Subscribe to Grid events and route to output channels.

Postal handles human-facing output (Slack, email, terminal).
This bridge subscribes to Grid events that need human notification
and routes them through Postal's existing channels.

USAGE:
    from postal.grid_bridge import PostalGridBridge

    bridge = PostalGridBridge()
    bridge.connect()

INTEGRATION:
    Import this in factory/daemon.py or a startup script to wire Grid → Postal.
"""

import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger("paradise.postal.grid_bridge")


class PostalGridBridge:
    """Subscribes to Grid events and routes to Postal output channels."""

    def __init__(self):
        """Initialize the bridge (connections lazy-loaded)."""
        self._grid = None
        self._postal = None
        self._slack = None
        self._subscribed = False
        logger.info("PostalGridBridge initialized")

    def connect(self) -> bool:
        """
        Subscribe to relevant Grid topics.

        Returns:
            True if successfully connected
        """
        if self._subscribed:
            logger.warning("Bridge already connected")
            return True

        # Lazy import Grid
        try:
            from controltower.grid import get_grid
            self._grid = get_grid()
            logger.info("Grid connection established")
        except ImportError as e:
            logger.error(f"Failed to import Grid: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to Grid: {e}")
            return False

        # Lazy import Postal components
        try:
            from postal.slack_channel import SlackChannel
            self._slack = SlackChannel()
            logger.info("Slack channel loaded")
        except ImportError as e:
            logger.warning(f"SlackChannel not available: {e}")
        except Exception as e:
            logger.warning(f"Failed to load SlackChannel: {e}")

        # Subscribe to relevant topics
        try:
            # Factory ticket completions (P0/P1 only)
            self._grid.subscribe("factory.ticket.completed", self._on_ticket_completed)

            # Trust updates (notify on trust changes)
            self._grid.subscribe("controltower.trust.updated", self._on_trust_updated)

            # Postal escalations (route to appropriate channel)
            self._grid.subscribe("postal.escalation.created", self._on_escalation_created)

            # Proposals (notify for human review)
            self._grid.subscribe("proposal.submitted", self._on_proposal_submitted)
            self._grid.subscribe("proposal.approved", self._on_proposal_approved)
            self._grid.subscribe("proposal.rejected", self._on_proposal_rejected)

            # Radar remediation (notify on auto-recovery)
            self._grid.subscribe("radar.remediation.executed", self._on_radar_remediation)

            # Infrastructure deployments (notify on completion)
            self._grid.subscribe("infrastructure.deployment.completed", self._on_deployment_completed)

            self._subscribed = True
            logger.info("Successfully subscribed to Grid topics")
            return True

        except Exception as e:
            logger.error(f"Failed to subscribe to Grid topics: {e}")
            return False

    async def _on_ticket_completed(self, event):
        """Handle factory.ticket.completed — notify on high-priority completions."""
        try:
            data = event.data
            ticket_id = data.get("ticket_id", "unknown")
            status = data.get("status", "unknown")
            duration_ms = data.get("duration_ms", 0)

            # Only notify on P0/P1 (high priority) completions
            priority = data.get("priority", "P3")
            if priority not in ["P0", "P1"]:
                return

            message = (
                f"✅ High-priority ticket completed\n"
                f"Ticket: {ticket_id}\n"
                f"Priority: {priority}\n"
                f"Status: {status}\n"
                f"Duration: {duration_ms}ms"
            )

            urgency = "high" if priority == "P0" else "normal"
            self._route_notification("factory", message, urgency)

        except Exception as e:
            logger.error(f"Error handling ticket.completed: {e}")

    async def _on_trust_updated(self, event):
        """Handle controltower.trust.updated — notify on trust level changes."""
        try:
            data = event.data
            agent_id = data.get("agent_id", "unknown")
            old_level = data.get("old_level", 0)
            new_level = data.get("new_level", 0)

            # Only notify on significant changes (promotion or demotion)
            if abs(new_level - old_level) < 1:
                return

            direction = "⬆️" if new_level > old_level else "⬇️"
            message = (
                f"{direction} Trust level changed\n"
                f"Agent: {agent_id}\n"
                f"Change: L{old_level} → L{new_level}"
            )

            urgency = "high" if new_level < old_level else "info"
            self._route_notification("controltower", message, urgency)

        except Exception as e:
            logger.error(f"Error handling trust.updated: {e}")

    async def _on_escalation_created(self, event):
        """Handle postal.escalation.created — route to appropriate channel."""
        try:
            data = event.data
            escalation_id = data.get("escalation_id", "unknown")
            urgency = data.get("urgency", "normal")
            source_building = data.get("source_building", "unknown")

            message = (
                f"🚨 Escalation created\n"
                f"ID: {escalation_id}\n"
                f"Source: {source_building}\n"
                f"Urgency: {urgency}"
            )

            self._route_notification("postal", message, urgency)

        except Exception as e:
            logger.error(f"Error handling escalation.created: {e}")

    async def _on_proposal_submitted(self, event):
        """Handle proposal.submitted — notify for human review if needed."""
        try:
            data = event.data
            proposal_id = data.get("proposal_id", "unknown")
            agent_id = data.get("agent_id", "unknown")
            source_building = data.get("source_building", "unknown")
            proposal_type = data.get("type", "unknown")
            title = data.get("title", "No title")
            priority = data.get("priority", "P3")

            message = (
                f"📋 Proposal submitted for review\n"
                f"ID: {proposal_id}\n"
                f"Type: {proposal_type}\n"
                f"Title: {title}\n"
                f"Agent: {agent_id}\n"
                f"Source: {source_building}\n"
                f"Priority: {priority}"
            )

            urgency = "high" if priority in ["P0", "P1"] else "normal"
            self._route_notification("controltower", message, urgency)

        except Exception as e:
            logger.error(f"Error handling proposal.submitted: {e}")

    async def _on_proposal_approved(self, event):
        """Handle proposal.approved — notify submitter."""
        try:
            data = event.data
            proposal_id = data.get("proposal_id", "unknown")
            directive_id = data.get("directive_id", "unknown")
            reviewed_by = data.get("reviewed_by", "unknown")

            message = (
                f"✅ Proposal approved\n"
                f"Proposal: {proposal_id}\n"
                f"Directive: {directive_id}\n"
                f"Reviewed by: {reviewed_by}"
            )

            self._route_notification("controltower", message, "info")

        except Exception as e:
            logger.error(f"Error handling proposal.approved: {e}")

    async def _on_proposal_rejected(self, event):
        """Handle proposal.rejected — notify submitter."""
        try:
            data = event.data
            proposal_id = data.get("proposal_id", "unknown")
            reason = data.get("reason", "No reason provided")
            reviewed_by = data.get("reviewed_by", "unknown")

            message = (
                f"❌ Proposal rejected\n"
                f"Proposal: {proposal_id}\n"
                f"Reason: {reason}\n"
                f"Reviewed by: {reviewed_by}"
            )

            self._route_notification("controltower", message, "warning")

        except Exception as e:
            logger.error(f"Error handling proposal.rejected: {e}")

    async def _on_radar_remediation(self, event):
        """Handle radar.remediation.executed — notify on auto-recovery actions."""
        try:
            data = event.data
            remediation_type = data.get("type", "unknown")
            original_id = data.get("original_id", "")
            new_id = data.get("new_id", "")
            ticket_id = data.get("ticket_id", "")
            retry_count = data.get("retry_count", 0)

            message = (
                f"🔧 Radar auto-remediation executed\n"
                f"Type: {remediation_type}\n"
            )

            if original_id:
                message += f"Original: {original_id}\n"
            if new_id:
                message += f"New: {new_id}\n"
            if ticket_id:
                message += f"Ticket: {ticket_id}\n"
            if retry_count > 0:
                message += f"Retry: {retry_count}\n"

            self._route_notification("controltower", message, "info")

        except Exception as e:
            logger.error(f"Error handling radar.remediation: {e}")

    async def _on_deployment_completed(self, event):
        """Handle infrastructure.deployment.completed — notify on completion."""
        try:
            data = event.data
            deployment_id = data.get("deployment_id", "unknown")
            status = data.get("status", "unknown")
            duration_ms = data.get("duration_ms", 0)

            emoji = "✅" if status == "success" else "❌"
            message = (
                f"{emoji} Deployment completed\n"
                f"ID: {deployment_id}\n"
                f"Status: {status}\n"
                f"Duration: {duration_ms}ms"
            )

            urgency = "high" if status != "success" else "info"
            self._route_notification("infrastructure", message, urgency)

        except Exception as e:
            logger.error(f"Error handling deployment.completed: {e}")

    def _route_notification(self, channel: str, message: str, urgency: str = "info"):
        """
        Route a notification through Postal channels.

        Args:
            channel: Building/channel name
            message: Message text
            urgency: info, normal, high, critical
        """
        try:
            # Try Slack first
            if self._slack:
                try:
                    # Map urgency to Slack severity
                    severity_map = {
                        "info": "info",
                        "normal": "info",
                        "high": "warning",
                        "critical": "critical",
                    }
                    severity = severity_map.get(urgency, "info")

                    # Route to appropriate Slack channel
                    slack_channel = f"#paradise-{channel}"
                    self._slack.send_alert(slack_channel, message, severity)
                    logger.info(f"Sent notification to {slack_channel}")
                    return
                except Exception as e:
                    logger.warning(f"Failed to send Slack notification: {e}")

            # Fallback: write to stdout
            print(f"\n[{urgency.upper()}] {channel}: {message}\n")
            logger.info(f"Notification sent to stdout: {channel}")

            # Also log to file
            self._log_notification(channel, message, urgency)

        except Exception as e:
            logger.error(f"Failed to route notification: {e}")

    def _log_notification(self, channel: str, message: str, urgency: str):
        """Log notification to file."""
        try:
            log_dir = Path.home() / ".autonomous" / "paradise-city" / "postal" / "notifications"
            log_dir.mkdir(parents=True, exist_ok=True)

            log_file = log_dir / "notifications.jsonl"
            entry = {
                "timestamp": str(Path.ctime(Path.cwd())),
                "channel": channel,
                "urgency": urgency,
                "message": message,
            }

            with open(log_file, "a") as f:
                f.write(json.dumps(entry) + "\n")

        except Exception as e:
            logger.error(f"Failed to log notification: {e}")

    def status(self) -> dict:
        """Get bridge status."""
        return {
            "connected": self._subscribed,
            "grid_available": self._grid is not None,
            "slack_available": self._slack is not None,
        }


# Singleton instance
_bridge: Optional[PostalGridBridge] = None


def get_bridge() -> PostalGridBridge:
    """Get singleton PostalGridBridge instance."""
    global _bridge
    if _bridge is None:
        _bridge = PostalGridBridge()
    return _bridge


def main():
    """CLI for grid bridge."""
    import argparse

    parser = argparse.ArgumentParser(description="Postal Grid Bridge")
    parser.add_argument("command", choices=["status", "connect", "test"])

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    if args.command == "status":
        bridge = get_bridge()
        status = bridge.status()

        print("Postal Grid Bridge Status")
        print("-" * 40)
        print(f"Connected: {status['connected']}")
        print(f"Grid available: {status['grid_available']}")
        print(f"Slack available: {status['slack_available']}")

    elif args.command == "connect":
        bridge = get_bridge()
        success = bridge.connect()

        if success:
            print("Bridge connected successfully")
        else:
            print("Failed to connect bridge")

    elif args.command == "test":
        bridge = get_bridge()
        if bridge.connect():
            print("Bridge connected. Sending test notification...")
            bridge._route_notification(
                "test",
                "Test notification from Postal Grid Bridge",
                "info"
            )
            print("Test notification sent")
        else:
            print("Failed to connect bridge")


if __name__ == "__main__":
    main()
