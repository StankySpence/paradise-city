#!/usr/bin/env python3
"""
Paradise City Approval Watcher

Polls Slack for emoji reactions on approval messages to detect human responses.
This is the local-first approach - no webhooks needed.

REACTION MAPPING:
    👍 / :+1: / :thumbsup:     = APPROVE
    👎 / :-1: / :thumbsdown:   = DENY
    ⏸️ / :pause_button:        = DEFER (extend timeout)
    💬 / :speech_balloon:      = CHECK THREAD FOR COMMENT

USAGE:
    # As module
    from postal.approval_watcher import ApprovalWatcher

    watcher = ApprovalWatcher()
    watcher.track_approval(message_ts, channel, escalation_id)

    # Check for responses
    responses = watcher.check_pending()
    for resp in responses:
        if resp.decision == "approve":
            # Handle approval
        elif resp.decision == "deny":
            # Handle denial

    # CLI
    python -m postal.approval_watcher check
    python -m postal.approval_watcher status
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError


class ApprovalDecision(Enum):
    """Possible approval decisions."""

    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    DEFERRED = "deferred"
    TIMEOUT = "timeout"


# Reaction to decision mapping
APPROVAL_REACTIONS = {
    "+1": ApprovalDecision.APPROVED,
    "thumbsup": ApprovalDecision.APPROVED,
    "white_check_mark": ApprovalDecision.APPROVED,
    "heavy_check_mark": ApprovalDecision.APPROVED,
    "-1": ApprovalDecision.DENIED,
    "thumbsdown": ApprovalDecision.DENIED,
    "x": ApprovalDecision.DENIED,
    "no_entry": ApprovalDecision.DENIED,
    "pause_button": ApprovalDecision.DEFERRED,
    "hourglass": ApprovalDecision.DEFERRED,
}


@dataclass
class PendingApproval:
    """A pending approval request."""

    escalation_id: str
    message_ts: str
    channel: str
    created_at: datetime
    timeout_at: Optional[datetime] = None
    context: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "escalation_id": self.escalation_id,
            "message_ts": self.message_ts,
            "channel": self.channel,
            "created_at": self.created_at.isoformat(),
            "timeout_at": self.timeout_at.isoformat() if self.timeout_at else None,
            "context": self.context,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PendingApproval":
        return cls(
            escalation_id=data["escalation_id"],
            message_ts=data["message_ts"],
            channel=data["channel"],
            created_at=datetime.fromisoformat(data["created_at"]),
            timeout_at=datetime.fromisoformat(data["timeout_at"])
            if data.get("timeout_at")
            else None,
            context=data.get("context", {}),
        )


@dataclass
class ApprovalResponse:
    """A resolved approval decision."""

    escalation_id: str
    decision: ApprovalDecision
    responder: Optional[str] = None  # Slack user ID
    comment: Optional[str] = None
    resolved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "escalation_id": self.escalation_id,
            "decision": self.decision.value,
            "responder": self.responder,
            "comment": self.comment,
            "resolved_at": self.resolved_at.isoformat(),
        }


class ApprovalWatcher:
    """
    Watches for approval responses via emoji reactions.

    Stores pending approvals in a JSON file and polls Slack
    for reactions to determine human decisions.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        storage_path: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.logger = logger or logging.getLogger("paradise.postal.approvals")

        # Load token from secrets if not provided
        if token is None:
            token = self._load_token()
        self.token = token
        self._client: Optional[WebClient] = None

        # Storage path for pending approvals
        if storage_path is None:
            storage_path = (
                Path.home() / ".autonomous" / "paradise-city" / "postal" / "pending_approvals.json"
            )
        self.storage_path = storage_path
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

        # Load existing pending approvals
        self._pending: dict[str, PendingApproval] = {}
        self._load_pending()

    def _load_token(self) -> Optional[str]:
        """Load Slack token from secrets file."""
        secrets_file = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if not secrets_file.exists():
            return None

        for line in secrets_file.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                key = key.strip()
                if key.startswith("export "):
                    key = key[7:]
                if key == "SLACK_MCP_XOXP_TOKEN":
                    return value.strip().strip('"').strip("'")

        return os.environ.get("SLACK_MCP_XOXP_TOKEN")

    @property
    def client(self) -> WebClient:
        """Get or create Slack WebClient."""
        if self._client is None:
            if not self.token:
                raise RuntimeError("No Slack token configured")
            self._client = WebClient(token=self.token)
        return self._client

    @property
    def enabled(self) -> bool:
        """Check if watcher is enabled."""
        return self.token is not None

    def _load_pending(self):
        """Load pending approvals from storage."""
        if self.storage_path.exists():
            try:
                data = json.loads(self.storage_path.read_text())
                self._pending = {k: PendingApproval.from_dict(v) for k, v in data.items()}
                self.logger.info(f"Loaded {len(self._pending)} pending approvals")
            except (json.JSONDecodeError, KeyError) as e:
                self.logger.error(f"Failed to load pending approvals: {e}")
                self._pending = {}

    def _save_pending(self):
        """Save pending approvals to storage."""
        data = {k: v.to_dict() for k, v in self._pending.items()}
        self.storage_path.write_text(json.dumps(data, indent=2))

    def track_approval(
        self,
        message_ts: str,
        channel: str,
        escalation_id: str,
        timeout_minutes: int = 60,
        context: Optional[dict] = None,
    ) -> PendingApproval:
        """
        Start tracking an approval request.

        Args:
            message_ts: Slack message timestamp
            channel: Channel ID or name
            escalation_id: Paradise City escalation ID
            timeout_minutes: Minutes until auto-timeout (0 = no timeout)
            context: Additional context to store

        Returns:
            PendingApproval object
        """
        now = datetime.now(timezone.utc)
        timeout_at = None
        if timeout_minutes > 0:
            from datetime import timedelta

            timeout_at = now + timedelta(minutes=timeout_minutes)

        approval = PendingApproval(
            escalation_id=escalation_id,
            message_ts=message_ts,
            channel=channel,
            created_at=now,
            timeout_at=timeout_at,
            context=context or {},
        )

        self._pending[escalation_id] = approval
        self._save_pending()

        self.logger.info(f"Tracking approval: {escalation_id} in {channel}")
        return approval

    def check_pending(self) -> list[ApprovalResponse]:
        """
        Check all pending approvals for responses.

        Returns:
            List of resolved ApprovalResponse objects
        """
        if not self.enabled:
            self.logger.warning("Approval watcher not enabled (no token)")
            return []

        responses = []
        resolved_ids = []
        now = datetime.now(timezone.utc)

        for escalation_id, approval in self._pending.items():
            # Check for timeout first
            if approval.timeout_at and now > approval.timeout_at:
                responses.append(
                    ApprovalResponse(
                        escalation_id=escalation_id,
                        decision=ApprovalDecision.TIMEOUT,
                    )
                )
                resolved_ids.append(escalation_id)
                self.logger.info(f"Approval {escalation_id} timed out")
                continue

            # Check for reactions
            response = self._check_reactions(approval)
            if response:
                responses.append(response)
                resolved_ids.append(escalation_id)

                # If deferred, extend timeout instead of removing
                if response.decision == ApprovalDecision.DEFERRED:
                    from datetime import timedelta

                    approval.timeout_at = now + timedelta(minutes=30)
                    resolved_ids.remove(escalation_id)  # Keep tracking
                    self._save_pending()

        # Remove resolved approvals
        for eid in resolved_ids:
            del self._pending[eid]

        if resolved_ids:
            self._save_pending()

        return responses

    def _check_reactions(self, approval: PendingApproval) -> Optional[ApprovalResponse]:
        """Check a message for approval reactions."""
        try:
            result = self.client.reactions_get(
                channel=approval.channel,
                timestamp=approval.message_ts,
            )

            if not result["ok"]:
                return None

            message = result.get("message", {})
            reactions = message.get("reactions", [])

            for reaction in reactions:
                reaction_name = reaction["name"]
                if reaction_name in APPROVAL_REACTIONS:
                    decision = APPROVAL_REACTIONS[reaction_name]
                    responder = reaction["users"][0] if reaction.get("users") else None

                    self.logger.info(
                        f"Approval {approval.escalation_id}: {decision.value} "
                        f"(reaction: {reaction_name}, user: {responder})"
                    )

                    # Check for thread comment if needed
                    comment = None
                    if decision in (ApprovalDecision.DENIED, ApprovalDecision.DEFERRED):
                        comment = self._get_thread_comment(approval)

                    return ApprovalResponse(
                        escalation_id=approval.escalation_id,
                        decision=decision,
                        responder=responder,
                        comment=comment,
                    )

            return None

        except SlackApiError as e:
            self.logger.error(f"Failed to get reactions for {approval.escalation_id}: {e}")
            return None

    def _get_thread_comment(self, approval: PendingApproval) -> Optional[str]:
        """Get the first reply in a thread as a comment."""
        try:
            result = self.client.conversations_replies(
                channel=approval.channel,
                ts=approval.message_ts,
                limit=5,
            )

            if result["ok"]:
                messages = result.get("messages", [])
                # Skip the first message (the original)
                for msg in messages[1:]:
                    if msg.get("text"):
                        return msg["text"]

            return None

        except SlackApiError as e:
            self.logger.debug(f"Failed to get thread replies: {e}")
            return None

    def get_pending(self) -> list[PendingApproval]:
        """Get all pending approvals."""
        return list(self._pending.values())

    def cancel_approval(self, escalation_id: str) -> bool:
        """Cancel a pending approval."""
        if escalation_id in self._pending:
            del self._pending[escalation_id]
            self._save_pending()
            self.logger.info(f"Cancelled approval: {escalation_id}")
            return True
        return False

    def status(self) -> dict:
        """Get watcher status."""
        return {
            "enabled": self.enabled,
            "pending_count": len(self._pending),
            "pending": [a.to_dict() for a in self._pending.values()],
            "storage_path": str(self.storage_path),
        }

    def _format_approval_message(self, request: dict, template: str = "default") -> str:
        """
        Format approval request message using templates.

        Args:
            request: Dict with keys: title, description, escalation_id, urgency, context
            template: Template type (default, budget_approval, deploy_approval, trust_promotion, security_override)

        Returns:
            Formatted Slack message string
        """
        title = request.get("title", "Approval Required")
        description = request.get("description", "")
        escalation_id = request.get("escalation_id", "UNKNOWN")
        urgency = request.get("urgency", "normal")
        context = request.get("context", {})

        # Base header
        urgency_emoji = "🔴" if urgency == "urgent" else "🟡" if urgency == "high" else "🟢"
        header = f"{urgency_emoji} *{title}*\n`{escalation_id}`\n"

        # Template-specific formatting
        if template == "budget_approval":
            cost = context.get("cost", "unknown")
            tier = context.get("tier", "unknown")
            task = context.get("task", "unknown")
            return (
                f"{header}\n"
                f"💰 *Budget Approval Required*\n"
                f"• Cost: `${cost}`\n"
                f"• Tier: `{tier}`\n"
                f"• Task: {task}\n\n"
                f"{description}\n\n"
                f"React: 👍 approve | 👎 deny | ⏸️ defer"
            )

        elif template == "deploy_approval":
            target = context.get("target", "unknown")
            version = context.get("version", "unknown")
            changes = context.get("changes", [])
            changes_text = (
                "\n".join([f"  • {c}" for c in changes]) if changes else "  • No changes listed"
            )
            return (
                f"{header}\n"
                f"🚀 *Deployment Approval*\n"
                f"• Target: `{target}`\n"
                f"• Version: `{version}`\n"
                f"• Changes:\n{changes_text}\n\n"
                f"{description}\n\n"
                f"React: 👍 approve | 👎 deny | ⏸️ defer"
            )

        elif template == "trust_promotion":
            agent_id = context.get("agent_id", "unknown")
            current_level = context.get("current_level", "unknown")
            proposed_level = context.get("proposed_level", "unknown")
            success_rate = context.get("success_rate", "unknown")
            return (
                f"{header}\n"
                f"⬆️ *Trust Level Promotion*\n"
                f"• Agent: `{agent_id}`\n"
                f"• Current: L{current_level} → Proposed: L{proposed_level}\n"
                f"• Success Rate: {success_rate}\n\n"
                f"{description}\n\n"
                f"React: 👍 approve | 👎 deny | ⏸️ defer"
            )

        elif template == "security_override":
            operation = context.get("operation", "unknown")
            risk_level = context.get("risk_level", "medium")
            reason = context.get("reason", "Not specified")
            return (
                f"{header}\n"
                f"🔐 *Security Override Request*\n"
                f"• Operation: `{operation}`\n"
                f"• Risk Level: `{risk_level}`\n"
                f"• Reason: {reason}\n\n"
                f"{description}\n\n"
                f"⚠️ *Manual approval required for security-sensitive operation*\n"
                f"React: 👍 approve | 👎 deny | 💬 comment"
            )

        else:  # default template
            return f"{header}\n{description}\n\nReact: 👍 approve | 👎 deny | ⏸️ defer"

    def get_pending_approvals_summary(self) -> dict:
        """
        Get summary of pending approvals grouped by urgency and type.

        Returns:
            Dict with:
                - total: Total pending count
                - by_urgency: Dict of urgency -> count
                - by_age: Dict of age ranges -> count
                - oldest: Oldest approval dict (or None)
                - expiring_soon: List of approvals expiring in < 10 minutes
        """
        now = datetime.now(timezone.utc)
        summary = {
            "total": len(self._pending),
            "by_urgency": {"urgent": 0, "high": 0, "normal": 0, "low": 0},
            "by_age": {"<5min": 0, "5-30min": 0, "30min-1hr": 0, ">1hr": 0},
            "oldest": None,
            "expiring_soon": [],
        }

        oldest_approval = None
        oldest_age = None

        for approval in self._pending.values():
            # Age calculation
            age = now - approval.created_at
            age_minutes = age.total_seconds() / 60

            if age_minutes < 5:
                summary["by_age"]["<5min"] += 1
            elif age_minutes < 30:
                summary["by_age"]["5-30min"] += 1
            elif age_minutes < 60:
                summary["by_age"]["30min-1hr"] += 1
            else:
                summary["by_age"][">1hr"] += 1

            # Track oldest
            if oldest_age is None or age > oldest_age:
                oldest_age = age
                oldest_approval = approval

            # Urgency grouping (from context)
            urgency = approval.context.get("urgency", "normal")
            if urgency in summary["by_urgency"]:
                summary["by_urgency"][urgency] += 1
            else:
                summary["by_urgency"]["normal"] += 1

            # Expiring soon check
            if approval.timeout_at:
                time_remaining = approval.timeout_at - now
                if time_remaining.total_seconds() / 60 < 10:
                    summary["expiring_soon"].append(
                        {
                            "escalation_id": approval.escalation_id,
                            "minutes_remaining": time_remaining.total_seconds() / 60,
                            "age_minutes": age_minutes,
                        }
                    )

        # Add oldest approval details
        if oldest_approval:
            summary["oldest"] = {
                "escalation_id": oldest_approval.escalation_id,
                "age_minutes": (now - oldest_approval.created_at).total_seconds() / 60,
                "channel": oldest_approval.channel,
            }

        return summary

    def bulk_approve(self, escalation_ids: list, responder: str) -> dict:
        """
        Approve multiple pending approvals at once.

        Args:
            escalation_ids: List of escalation IDs to approve
            responder: User ID or name performing bulk approval

        Returns:
            Dict with:
                - approved: List of successfully approved IDs
                - not_found: List of IDs that weren't pending
                - errors: List of {id, error} dicts for failures
        """
        result = {
            "approved": [],
            "not_found": [],
            "errors": [],
        }

        for escalation_id in escalation_ids:
            if escalation_id not in self._pending:
                result["not_found"].append(escalation_id)
                continue

            try:
                # Remove from pending
                approval = self._pending[escalation_id]
                del self._pending[escalation_id]
                result["approved"].append(escalation_id)

                self.logger.info(
                    f"Bulk approved {escalation_id} by {responder} "
                    f"(age: {(datetime.now(timezone.utc) - approval.created_at).total_seconds() / 60:.1f}m)"
                )

            except Exception as e:
                result["errors"].append(
                    {
                        "escalation_id": escalation_id,
                        "error": str(e),
                    }
                )
                self.logger.error(f"Failed to bulk approve {escalation_id}: {e}")

        # Save updated pending state
        if result["approved"]:
            self._save_pending()

        return result


# Singleton instance
_watcher: Optional[ApprovalWatcher] = None


def get_watcher() -> ApprovalWatcher:
    """Get singleton ApprovalWatcher instance."""
    global _watcher
    if _watcher is None:
        _watcher = ApprovalWatcher()
    return _watcher


def main():
    """CLI for approval watcher."""
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Approval Watcher")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status command
    subparsers.add_parser("status", help="Show watcher status")

    # check command
    subparsers.add_parser("check", help="Check for approval responses")

    # list command
    subparsers.add_parser("list", help="List pending approvals")

    # cancel command
    cancel_parser = subparsers.add_parser("cancel", help="Cancel a pending approval")
    cancel_parser.add_argument("escalation_id", help="Escalation ID to cancel")

    # test command
    test_parser = subparsers.add_parser("test", help="Send test approval request")
    test_parser.add_argument("--channel", default="#paradise-city", help="Channel")

    args = parser.parse_args()
    watcher = get_watcher()

    if args.command == "status":
        status = watcher.status()
        print("Approval Watcher Status")
        print("-" * 40)
        print(f"Enabled: {status['enabled']}")
        print(f"Pending: {status['pending_count']}")
        print(f"Storage: {status['storage_path']}")

    elif args.command == "check":
        print("Checking for approval responses...")
        responses = watcher.check_pending()

        if not responses:
            print("No responses found")
        else:
            for resp in responses:
                print(f"\n{resp.escalation_id}:")
                print(f"  Decision: {resp.decision.value}")
                if resp.responder:
                    print(f"  Responder: {resp.responder}")
                if resp.comment:
                    print(f"  Comment: {resp.comment}")

    elif args.command == "list":
        pending = watcher.get_pending()
        if not pending:
            print("No pending approvals")
        else:
            print(f"Pending approvals ({len(pending)}):")
            for a in pending:
                age = datetime.now(timezone.utc) - a.created_at
                print(f"\n  {a.escalation_id}:")
                print(f"    Channel: {a.channel}")
                print(f"    Age: {age.total_seconds() / 60:.1f} minutes")
                if a.timeout_at:
                    remaining = a.timeout_at - datetime.now(timezone.utc)
                    print(f"    Timeout in: {remaining.total_seconds() / 60:.1f} minutes")

    elif args.command == "cancel":
        if watcher.cancel_approval(args.escalation_id):
            print(f"Cancelled: {args.escalation_id}")
        else:
            print(f"Not found: {args.escalation_id}")

    elif args.command == "test":
        from postal.slack_channel import SlackChannel

        slack = SlackChannel()
        if not slack.enabled:
            print("Slack not configured")
            return

        escalation_id = f"TEST-{int(time.time())}"

        # Send test approval request
        ts = slack.send_approval_request(
            channel=args.channel,
            title="Test Approval Request",
            description="This is a test. React with 👍 to approve or 👎 to deny.",
            escalation_id=escalation_id,
            urgency="normal",
            context={"test": True, "source": "CLI"},
        )

        if ts:
            # Resolve channel name to ID for tracking
            channel_id = args.channel
            if args.channel.startswith("#"):
                channels = slack.list_channels()
                for c in channels:
                    if c["name"] == args.channel.lstrip("#"):
                        channel_id = c["id"]
                        break

            watcher.track_approval(
                message_ts=ts,
                channel=channel_id,
                escalation_id=escalation_id,
                timeout_minutes=5,
                context={"test": True},
            )
            print(f"Test approval sent: {escalation_id}")
            print(f"Message: {ts}")
            print("\nReact with 👍 or 👎 then run: python -m postal.approval_watcher check")
        else:
            print("Failed to send test approval")


if __name__ == "__main__":
    main()
