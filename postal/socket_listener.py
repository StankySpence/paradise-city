#!/usr/bin/env python3
"""
Paradise City Socket Mode Listener

Real-time listener for Slack events using Socket Mode.
Receives button clicks, @mentions, and slash commands instantly.

REQUIRES:
    - App-level token (xapp-...) with connections:write scope
    - Bot token (xoxb-...) with required bot scopes
    - Socket Mode enabled in Slack app settings

SETUP:
    1. Go to your Slack app settings
    2. Enable Socket Mode under "Socket Mode"
    3. Generate an App-Level Token with connections:write
    4. Add token to ~/.secrets/MASTER_KEYS.env as SLACK_APP_TOKEN

USAGE:
    # Start listener daemon
    python -m postal.socket_listener start

    # Check status
    python -m postal.socket_listener status

    # Test mode (verbose logging)
    python -m postal.socket_listener start --verbose
"""

import json
import logging
import os
import signal
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

# Check for slack_bolt availability
try:
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    BOLT_AVAILABLE = True
except ImportError:
    BOLT_AVAILABLE = False
    App = None
    SocketModeHandler = None


@dataclass
class InteractionEvent:
    """A Slack interaction event."""

    event_type: str  # button_click, message, mention, command
    action_id: Optional[str] = None
    user_id: Optional[str] = None
    channel_id: Optional[str] = None
    message_ts: Optional[str] = None
    value: Optional[str] = None
    text: Optional[str] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)


class SocketListener:
    """
    Socket Mode listener for real-time Slack events.

    Handles:
    - Button clicks (approval approve/deny)
    - App mentions (@bot)
    - Slash commands (future)
    """

    def __init__(
        self,
        app_token: Optional[str] = None,
        bot_token: Optional[str] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.logger = logger or logging.getLogger("paradise.postal.socket")

        if not BOLT_AVAILABLE:
            self.logger.warning("slack_bolt not installed. Run: uv add slack-bolt")
            self.enabled = False
            return

        # Load tokens
        self.app_token = app_token or self._load_token("SLACK_APP_TOKEN")
        self.bot_token = (
            bot_token
            or self._load_token("SLACK_BOT_POSTAL")
            or self._load_token("SLACK_MCP_XOXP_TOKEN")
        )

        self.enabled = bool(self.app_token and self.bot_token)

        if not self.enabled:
            if not self.app_token:
                self.logger.warning("SLACK_APP_TOKEN not configured (needed for Socket Mode)")
            if not self.bot_token:
                self.logger.warning("No bot token configured")
            return

        # Initialize Bolt app
        self.app = App(token=self.bot_token)
        self.handler: Optional[SocketModeHandler] = None

        # Callback registry
        self._callbacks: dict[str, list[Callable]] = {
            "approval": [],
            "mention": [],
            "message": [],
        }

        # Set up event handlers
        self._setup_handlers()

    def _load_token(self, key: str) -> Optional[str]:
        """Load token from secrets file or environment."""
        secrets_file = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets_file.exists():
            for line in secrets_file.read_text().splitlines():
                if "=" in line and not line.startswith("#"):
                    k, _, v = line.partition("=")
                    k = k.strip()
                    if k.startswith("export "):
                        k = k[7:]
                    if k == key:
                        return v.strip().strip('"').strip("'")
        return os.environ.get(key)

    def _setup_handlers(self):
        """Set up Slack event handlers."""
        if not self.enabled:
            return

        # Handle approval button clicks
        @self.app.action({"action_id": "approve_.*"})
        def handle_approve(ack, body, client):
            ack()
            self._handle_approval_action(body, "approve", client)

        @self.app.action({"action_id": "deny_.*"})
        def handle_deny(ack, body, client):
            ack()
            self._handle_approval_action(body, "deny", client)

        @self.app.action({"action_id": "comment_.*"})
        def handle_comment(ack, body, client):
            ack()
            # Open a modal for comment input
            self._open_comment_modal(body, client)

        # Handle app mentions
        @self.app.event("app_mention")
        def handle_mention(event, say):
            self._handle_mention(event, say)

        # Handle direct messages
        @self.app.event("message")
        def handle_message(event, say):
            # Only handle DMs, not channel messages
            if event.get("channel_type") == "im":
                self._handle_dm(event, say)

    def _handle_approval_action(self, body: dict, action: str, client):
        """Handle approval button click."""
        action_data = body.get("actions", [{}])[0]
        action_id = action_data.get("action_id", "")

        # Extract escalation ID from action_id (e.g., "approve_ESC-123")
        parts = action_id.split("_", 1)
        escalation_id = parts[1] if len(parts) > 1 else None

        user_id = body.get("user", {}).get("id")
        channel_id = body.get("channel", {}).get("id")
        message_ts = body.get("message", {}).get("ts")

        # Parse value JSON if present
        value_str = action_data.get("value", "{}")
        try:
            value = json.loads(value_str)
        except json.JSONDecodeError:
            value = {"action": action, "id": escalation_id}

        event = InteractionEvent(
            event_type="button_click",
            action_id=action_id,
            user_id=user_id,
            channel_id=channel_id,
            message_ts=message_ts,
            value=json.dumps(value),
        )

        self.logger.info(f"Approval action: {action} for {escalation_id} by {user_id}")

        # Update the message to show it was handled
        try:
            # Get original message blocks and update
            original_blocks = body.get("message", {}).get("blocks", [])
            updated_blocks = self._update_approval_blocks(original_blocks, action, user_id)

            client.chat_update(
                channel=channel_id,
                ts=message_ts,
                blocks=updated_blocks,
                text=f"[{action.upper()}] by <@{user_id}>",
            )
        except Exception as e:
            self.logger.error(f"Failed to update message: {e}")

        # Notify callbacks
        for callback in self._callbacks.get("approval", []):
            try:
                callback(event, action, escalation_id)
            except Exception as e:
                self.logger.error(f"Callback error: {e}")

    def _update_approval_blocks(self, blocks: list, action: str, user_id: str) -> list:
        """Update blocks to show approval was handled."""
        updated = []
        for block in blocks:
            # Replace the actions block with a context showing the decision
            if block.get("type") == "actions":
                emoji = ":white_check_mark:" if action == "approve" else ":x:"
                updated.append(
                    {
                        "type": "context",
                        "elements": [
                            {
                                "type": "mrkdwn",
                                "text": f"{emoji} *{action.upper()}* by <@{user_id}> at {datetime.now(timezone.utc).strftime('%H:%M:%S UTC')}",
                            }
                        ],
                    }
                )
            else:
                updated.append(block)
        return updated

    def _open_comment_modal(self, body: dict, client):
        """Open a modal for adding a comment."""
        action_data = body.get("actions", [{}])[0]
        action_id = action_data.get("action_id", "")
        escalation_id = action_id.split("_", 1)[1] if "_" in action_id else ""

        try:
            client.views_open(
                trigger_id=body["trigger_id"],
                view={
                    "type": "modal",
                    "callback_id": f"comment_modal_{escalation_id}",
                    "title": {"type": "plain_text", "text": "Add Comment"},
                    "submit": {"type": "plain_text", "text": "Submit"},
                    "blocks": [
                        {
                            "type": "input",
                            "block_id": "comment_input",
                            "element": {
                                "type": "plain_text_input",
                                "action_id": "comment_text",
                                "multiline": True,
                                "placeholder": {
                                    "type": "plain_text",
                                    "text": "Enter your comment...",
                                },
                            },
                            "label": {"type": "plain_text", "text": "Comment"},
                        },
                    ],
                },
            )
        except Exception as e:
            self.logger.error(f"Failed to open modal: {e}")

    def _handle_mention(self, event: dict, say):
        """Handle @bot mention."""
        user_id = event.get("user")
        channel_id = event.get("channel")
        text = event.get("text", "")

        self.logger.info(f"Mention from {user_id} in {channel_id}: {text[:50]}...")

        interaction = InteractionEvent(
            event_type="mention",
            user_id=user_id,
            channel_id=channel_id,
            text=text,
        )

        # Notify callbacks
        for callback in self._callbacks.get("mention", []):
            try:
                response = callback(interaction)
                if response:
                    say(response)
            except Exception as e:
                self.logger.error(f"Mention callback error: {e}")

    def _handle_dm(self, event: dict, say):
        """Handle direct message to bot."""
        # Ignore bot's own messages
        if event.get("bot_id"):
            return

        user_id = event.get("user")
        text = event.get("text", "")

        self.logger.info(f"DM from {user_id}: {text[:50]}...")

        interaction = InteractionEvent(
            event_type="message",
            user_id=user_id,
            channel_id=event.get("channel"),
            text=text,
        )

        # Notify callbacks
        for callback in self._callbacks.get("message", []):
            try:
                response = callback(interaction)
                if response:
                    say(response)
            except Exception as e:
                self.logger.error(f"DM callback error: {e}")

    def on_approval(self, callback: Callable):
        """Register callback for approval actions."""
        self._callbacks["approval"].append(callback)
        return callback

    def on_mention(self, callback: Callable):
        """Register callback for @mentions."""
        self._callbacks["mention"].append(callback)
        return callback

    def on_message(self, callback: Callable):
        """Register callback for DMs."""
        self._callbacks["message"].append(callback)
        return callback

    def start(self, blocking: bool = True):
        """Start the Socket Mode listener."""
        if not self.enabled:
            self.logger.error("Socket listener not enabled (missing tokens)")
            return False

        self.handler = SocketModeHandler(self.app, self.app_token)

        self.logger.info("Starting Socket Mode listener...")

        if blocking:
            self.handler.start()
        else:
            self.handler.start_async()

        return True

    def stop(self):
        """Stop the listener."""
        if self.handler:
            self.handler.close()
            self.logger.info("Socket listener stopped")

    def status(self) -> dict:
        """Get listener status."""
        return {
            "enabled": self.enabled,
            "bolt_available": BOLT_AVAILABLE,
            "app_token_configured": bool(self.app_token),
            "bot_token_configured": bool(self.bot_token),
            "callbacks": {k: len(v) for k, v in self._callbacks.items()},
        }


# Singleton instance
_listener: Optional[SocketListener] = None


def get_listener() -> SocketListener:
    """Get singleton SocketListener instance."""
    global _listener
    if _listener is None:
        _listener = SocketListener()
    return _listener


def main():
    """CLI for socket listener."""
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Socket Mode Listener")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status command
    subparsers.add_parser("status", help="Show listener status")

    # start command
    start_parser = subparsers.add_parser("start", help="Start the listener")
    start_parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()

    if args.command == "status":
        listener = get_listener()
        status = listener.status()

        print("Socket Mode Listener Status")
        print("-" * 40)
        print(f"Enabled: {status['enabled']}")
        print(f"Slack Bolt available: {status['bolt_available']}")
        print(f"App token configured: {status['app_token_configured']}")
        print(f"Bot token configured: {status['bot_token_configured']}")

        if not status["bolt_available"]:
            print("\nInstall slack-bolt: uv add slack-bolt")
        if not status["app_token_configured"]:
            print("\nAdd SLACK_APP_TOKEN to ~/.secrets/MASTER_KEYS.env")
            print("Get it from: Slack App Settings > Socket Mode > App-Level Tokens")

    elif args.command == "start":
        if args.verbose:
            logging.basicConfig(level=logging.DEBUG)
        else:
            logging.basicConfig(level=logging.INFO)

        listener = get_listener()

        if not listener.enabled:
            print("Socket listener not enabled. Check status for details.")
            sys.exit(1)

        # Register default approval handler that logs to file
        @listener.on_approval
        def log_approval(event, action, escalation_id):
            log_path = (
                Path.home() / ".autonomous" / "paradise-city" / "postal" / "approval_log.jsonl"
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)

            entry = {
                "timestamp": event.timestamp.isoformat(),
                "escalation_id": escalation_id,
                "action": action,
                "user_id": event.user_id,
                "channel_id": event.channel_id,
            }

            with open(log_path, "a") as f:
                f.write(json.dumps(entry) + "\n")

            print(f"[{action.upper()}] {escalation_id} by {event.user_id}")

        # Handle graceful shutdown
        def signal_handler(sig, frame):
            print("\nShutting down...")
            listener.stop()
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        print("Starting Socket Mode listener (Ctrl+C to stop)...")
        listener.start()


if __name__ == "__main__":
    main()
