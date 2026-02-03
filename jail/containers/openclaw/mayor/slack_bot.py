"""
Slack bot for Mayor - receives messages and sends responses.

Uses Socket Mode for real-time bidirectional communication.
"""

import logging
import os
import re
import threading
from typing import Callable, Optional

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

logger = logging.getLogger(__name__)

SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.environ.get("SLACK_APP_TOKEN")


class MayorSlackBot:
    """
    Slack bot that receives messages and routes them to Mayor for processing.

    Uses Socket Mode for real-time communication without webhooks.
    """

    def __init__(
        self,
        on_message_callback: Callable[[str, str, str], str],
        bot_token: Optional[str] = None,
        app_token: Optional[str] = None,
    ):
        """
        Initialize the Slack bot.

        Args:
            on_message_callback: Async function(user_id, channel_id, message) -> response
            bot_token: Slack bot token (xoxb-...), defaults to env var
            app_token: Slack app token (xapp-...), defaults to env var
        """
        self.bot_token = bot_token or SLACK_BOT_TOKEN
        self.app_token = app_token or SLACK_APP_TOKEN

        if not self.bot_token:
            raise ValueError("SLACK_BOT_TOKEN required")
        if not self.app_token:
            raise ValueError("SLACK_APP_TOKEN required")

        self.on_message = on_message_callback
        self.app = App(token=self.bot_token)
        self._handler: Optional[SocketModeHandler] = None
        self._thread: Optional[threading.Thread] = None

        self._setup_handlers()
        logger.info("MayorSlackBot initialized")

    def _setup_handlers(self):
        """Set up Slack event handlers."""

        @self.app.event("app_mention")
        def handle_mention(event, say, client):
            """Handle @Mayor mentions."""
            user_id = event.get("user", "unknown")
            channel_id = event.get("channel", "unknown")
            text = event.get("text", "")

            # Remove the bot mention from the text
            # Format: <@U12345> message
            clean_text = re.sub(r"<@[A-Z0-9]+>\s*", "", text).strip()

            if not clean_text:
                say("I'm listening. What would you like me to help with?")
                return

            logger.info(f"Mention from {user_id} in {channel_id}: {clean_text[:100]}...")

            # Add thinking reaction
            try:
                client.reactions_add(
                    channel=channel_id,
                    timestamp=event.get("ts"),
                    name="thinking_face"
                )
            except Exception as e:
                logger.debug(f"Could not add reaction: {e}")

            try:
                # Process through Mayor
                response = self.on_message(user_id, channel_id, clean_text)

                # Remove thinking, add checkmark
                try:
                    client.reactions_remove(
                        channel=channel_id,
                        timestamp=event.get("ts"),
                        name="thinking_face"
                    )
                    client.reactions_add(
                        channel=channel_id,
                        timestamp=event.get("ts"),
                        name="white_check_mark"
                    )
                except Exception:
                    pass

                say(response)

            except Exception as e:
                logger.error(f"Error processing message: {e}")
                try:
                    client.reactions_remove(
                        channel=channel_id,
                        timestamp=event.get("ts"),
                        name="thinking_face"
                    )
                    client.reactions_add(
                        channel=channel_id,
                        timestamp=event.get("ts"),
                        name="x"
                    )
                except Exception:
                    pass
                say(f"Sorry, I encountered an error: {str(e)[:100]}")

        @self.app.event("reaction_added")
        def handle_reaction(event, client):
            """Handle reactions for approval workflow."""
            reaction = event.get("reaction", "")
            user_id = event.get("user", "unknown")
            item = event.get("item", {})

            # Only process approval reactions
            if reaction not in ("white_check_mark", "heavy_check_mark", "x", "negative_squared_cross_mark"):
                return

            logger.info(f"Approval reaction '{reaction}' from {user_id} on message {item}")
            # TODO: Wire into approval workflow in Phase 3

        @self.app.event("message")
        def handle_message(event, say, client):
            """Handle direct messages to the bot."""
            # Only handle DMs (channel type 'im')
            channel_type = event.get("channel_type", "")
            if channel_type != "im":
                return

            # Ignore bot messages
            if event.get("bot_id"):
                return

            user_id = event.get("user", "unknown")
            channel_id = event.get("channel", "unknown")
            text = event.get("text", "")

            if not text:
                return

            logger.info(f"DM from {user_id}: {text[:100]}...")

            try:
                response = self.on_message(user_id, channel_id, text)
                say(response)
            except Exception as e:
                logger.error(f"Error processing DM: {e}")
                say(f"Sorry, I encountered an error: {str(e)[:100]}")

    def start(self, blocking: bool = True):
        """
        Start the Slack bot.

        Args:
            blocking: If True, blocks the current thread. If False, runs in background thread.
        """
        self._handler = SocketModeHandler(self.app, self.app_token)

        if blocking:
            logger.info("Starting Slack bot (blocking)...")
            self._handler.start()
        else:
            logger.info("Starting Slack bot (background thread)...")
            self._thread = threading.Thread(target=self._handler.start, daemon=True)
            self._thread.start()

    def stop(self):
        """Stop the Slack bot."""
        if self._handler:
            logger.info("Stopping Slack bot...")
            self._handler.close()
            self._handler = None

    def health_check(self) -> bool:
        """Check if bot can connect to Slack."""
        try:
            response = self.app.client.auth_test()
            bot_user = response.get("user", "unknown")
            team = response.get("team", "unknown")
            logger.info(f"Slack connected as {bot_user} in {team}")
            return True
        except Exception as e:
            logger.error(f"Slack health check failed: {e}")
            return False
