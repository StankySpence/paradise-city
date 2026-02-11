#!/usr/bin/env python3
"""
Paradise City Slack Bot Registry

Manages multiple Slack bot identities for different buildings.
Each building can have its own bot with custom name and avatar.

SETUP:
    1. Create Slack Apps at https://api.slack.com/apps
    2. For each app:
       - Bot Token Scopes: chat:write, channels:read, channels:history
       - Install to workspace
       - Copy Bot User OAuth Token (xoxb-...)
    3. Add tokens to ~/.secrets/MASTER_KEYS.env:
       SLACK_BOT_CONTROLTOWER=xoxb-...
       SLACK_BOT_FACTORY=xoxb-...
       etc.

USAGE:
    from postal.slack_bots import get_building_bot, BotRegistry

    # Get bot for a specific building
    bot = get_building_bot("factory")
    bot.send_message("#command-center", "Task completed!")

    # Or use registry directly
    registry = BotRegistry()
    registry.send("controltower", "#alerts", "System alert!")
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

# Building configurations aligned with Paradise City v3 Architecture
# See CLAUDE.md for authoritative building list
#
# SLACK CHANNEL STRUCTURE (mirrors architecture):
#   #paradise-city     - Main system channel (city-wide alerts, cross-annex coordination)
#   #control-tower     - Command center (monitors EVERYTHING, escalations, strategic decisions)
#   #command-annex     - Command Annex group chat (Control Tower)
#   #factory-annex     - Factory Annex group chat (Factory, R&D)
#   #qa-annex          - QA Annex group chat (Test Track, Repair Shop)
#   #commons-annex     - Commons Annex group chat (Memory, Museum, Locksmith, Postal, Infrastructure, Street Sweeper)
#
# 5 Annexes, 15 Buildings (V3 Architecture):
# - Command Annex: Control Tower
# - Port Annex: Port, Customs, Immigration, Embassy
# - Factory Annex: Factory, R&D
# - QA Annex: Test Track, Repair Shop
# - Commons Annex: Memory, Museum, Locksmith, Postal, Infrastructure, Street Sweeper

# Channel assignments by annex
ANNEX_CHANNELS = {
    "command": "#command-annex",
    "factory": "#factory-annex",
    "qa": "#qa-annex",
    "commons": "#commons-annex",
    "external": "#commons-annex",  # Port uses commons channel
}

# Special channels
SYSTEM_CHANNEL = "#paradise-city"  # City-wide alerts, cross-annex coordination
CONTROL_CHANNEL = "#control-tower"  # Monitors everything, escalations, strategic decisions

BUILDING_CONFIGS = {
    # === COMMAND ANNEX (Thinking) ===
    "controltower": {
        "name": "Control Tower",
        "emoji": ":control_knobs:",
        "default_channel": CONTROL_CHANNEL,  # Control Tower monitors everything
        "annex_channel": ANNEX_CHANNELS["command"],
        "env_var": "SLACK_BOT_CONTROLTOWER",
        "annex": "command",
        "purpose": "Decisions, directives, planner, feedback, trust, Governor, Grid",
    },
    # === PORT ANNEX (LLM Interface - replaces Academy) ===
    "port": {
        "name": "Port",
        "emoji": ":anchor:",
        "default_channel": ANNEX_CHANNELS["external"],
        "annex_channel": ANNEX_CHANNELS["external"],
        "env_var": "SLACK_BOT_PORT",
        "annex": "port",
        "purpose": "LLM transport layer for Ollama and cloud providers",
    },
    "customs": {
        "name": "Customs",
        "emoji": ":passport_control:",
        "default_channel": ANNEX_CHANNELS["external"],
        "annex_channel": ANNEX_CHANNELS["external"],
        "env_var": "SLACK_BOT_CUSTOMS",
        "annex": "port",
        "purpose": "Tier routing, policy enforcement, model validation",
    },
    "immigration": {
        "name": "Immigration",
        "emoji": ":mortar_board:",
        "default_channel": ANNEX_CHANNELS["external"],
        "annex_channel": ANNEX_CHANNELS["external"],
        "env_var": "SLACK_BOT_IMMIGRATION",
        "annex": "port",
        "purpose": "Agent assembly, skill tree, swarm engine, charters",
    },
    "embassy": {
        "name": "Embassy",
        "emoji": ":classical_building:",
        "default_channel": ANNEX_CHANNELS["external"],
        "annex_channel": ANNEX_CHANNELS["external"],
        "env_var": "SLACK_BOT_EMBASSY",
        "annex": "port",
        "purpose": "Provider adapters for Claude, Gemini, OpenAI, Ollama",
    },
    # === FACTORY ANNEX (Building) ===
    "factory": {
        "name": "Factory",
        "emoji": ":factory:",
        "default_channel": ANNEX_CHANNELS["factory"],
        "annex_channel": ANNEX_CHANNELS["factory"],
        "env_var": "SLACK_BOT_FACTORY",
        "annex": "factory",
        "purpose": "Task orchestration, ticket lifecycle",
    },
    "rnd": {
        "name": "R&D",
        "emoji": ":microscope:",
        "default_channel": ANNEX_CHANNELS["factory"],
        "annex_channel": ANNEX_CHANNELS["factory"],
        "env_var": "SLACK_BOT_RND",
        "annex": "factory",
        "purpose": "Unified research + discovery (absorbed Library + Lab)",
    },
    # === QA ANNEX (Testing) ===
    "testtrack": {
        "name": "Test Track",
        "emoji": ":checkered_flag:",
        "default_channel": ANNEX_CHANNELS["qa"],
        "annex_channel": ANNEX_CHANNELS["qa"],
        "env_var": "SLACK_BOT_TESTTRACK",
        "annex": "qa",
        "purpose": "Automated test execution",
    },
    "repairshop": {
        "name": "Repair Shop",
        "emoji": ":wrench:",
        "default_channel": ANNEX_CHANNELS["qa"],
        "annex_channel": ANNEX_CHANNELS["qa"],
        "env_var": "SLACK_BOT_REPAIRSHOP",
        "annex": "qa",
        "purpose": "Debugging workflows",
    },
    # === COMMONS ANNEX (Shared Services) ===
    "memory": {
        "name": "Memory",
        "emoji": ":brain:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_MEMORY",
        "annex": "commons",
        "purpose": "Cognee-powered knowledge management",
    },
    "museum": {
        "name": "Museum",
        "emoji": ":classical_building:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_MUSEUM",
        "annex": "commons",
        "purpose": "Documentation, maps, artifacts",
    },
    "locksmith": {
        "name": "Locksmith",
        "emoji": ":key:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_LOCKSMITH",
        "annex": "commons",
        "purpose": "Credential vault (Rust)",
    },
    "postal": {
        "name": "Postal",
        "emoji": ":mailbox_with_mail:",
        "default_channel": SYSTEM_CHANNEL,  # Postal handles human-facing output to main channel
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_POSTAL",
        "annex": "commons",
        "purpose": "Human-in-the-loop output ONLY (reports, approvals)",
    },
    "infrastructure": {
        "name": "Infrastructure",
        "emoji": ":building_construction:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_INFRASTRUCTURE",
        "annex": "commons",
        "purpose": "Agent briefings, dispatch board",
    },
    "streetsweeper": {
        "name": "Street Sweeper",
        "emoji": ":broom:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_STREETSWEEPER",
        "annex": "commons",
        "purpose": "Health monitoring, system checks",
    },
    # === PORT (External Router) ===
    "port": {
        "name": "Port",
        "emoji": ":anchor:",
        "default_channel": ANNEX_CHANNELS["commons"],
        "annex_channel": ANNEX_CHANNELS["commons"],
        "env_var": "SLACK_BOT_PORT",
        "annex": "external",
        "purpose": "External API router, model tier routing",
    },
}


@dataclass
class BuildingBot:
    """A Slack bot for a specific building."""

    building: str
    name: str
    emoji: str
    default_channel: str
    annex_channel: str = ""  # Channel for annex-level communication
    annex: str = ""  # Which annex this building belongs to
    token: Optional[str] = None
    _client: Optional[WebClient] = None

    @property
    def enabled(self) -> bool:
        """Check if bot has a valid token."""
        return self.token is not None

    @property
    def client(self) -> WebClient:
        """Get or create Slack WebClient."""
        if self._client is None:
            if not self.token:
                raise RuntimeError(f"No token configured for {self.building}")
            self._client = WebClient(token=self.token)
        return self._client

    _channel_cache: dict[str, str] = None  # Shared cache for channel name -> ID

    def _resolve_channel(self, channel: str) -> str:
        """Resolve channel name to ID. Returns original if already an ID."""
        if not channel.startswith("#"):
            return channel

        channel_name = channel.lstrip("#")

        # Initialize cache if needed
        if BuildingBot._channel_cache is None:
            BuildingBot._channel_cache = {}

        # Check cache
        if channel_name in BuildingBot._channel_cache:
            return BuildingBot._channel_cache[channel_name]

        # Fetch and cache public channels (private requires groups:read scope)
        try:
            result = self.client.conversations_list(types="public_channel")
            if result["ok"]:
                for c in result["channels"]:
                    BuildingBot._channel_cache[c["name"]] = c["id"]

            return BuildingBot._channel_cache.get(channel_name, channel)
        except SlackApiError as e:
            logging.error(f"[{self.building}] Failed to list channels: {e}")
            return channel

    def send_message(
        self,
        channel: str,
        text: str,
        blocks: Optional[list[dict]] = None,
        thread_ts: Optional[str] = None,
    ) -> Optional[str]:
        """Send a message as this building's bot."""
        if not self.enabled:
            return None

        # Resolve channel name to ID if needed
        channel_id = self._resolve_channel(channel)

        try:
            result = self.client.chat_postMessage(
                channel=channel_id,
                text=text,
                blocks=blocks,
                thread_ts=thread_ts,
            )
            return result["ts"] if result["ok"] else None
        except SlackApiError as e:
            # Auto-join channel if not_in_channel error
            if e.response.get("error") == "not_in_channel":
                try:
                    self.client.conversations_join(channel=channel_id)
                    # Retry send
                    result = self.client.chat_postMessage(
                        channel=channel_id,
                        text=text,
                        blocks=blocks,
                        thread_ts=thread_ts,
                    )
                    return result["ts"] if result["ok"] else None
                except SlackApiError as join_error:
                    logging.error(f"[{self.building}] Failed to join channel: {join_error}")
                    return None
            logging.error(f"[{self.building}] Slack error: {e}")
            return None

    def send_status(
        self,
        channel: str,
        title: str,
        status: str,
        details: Optional[dict] = None,
    ) -> Optional[str]:
        """Send a status update with building identity."""
        status_emoji = {
            "pending": ":hourglass_flowing_sand:",
            "in_progress": ":arrow_forward:",
            "completed": ":white_check_mark:",
            "failed": ":x:",
            "blocked": ":no_entry:",
        }
        s_emoji = status_emoji.get(status.lower(), ":information_source:")

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{self.emoji} *{self.name}* | {s_emoji} *{title}*\nStatus: `{status}`",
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
            text=f"[{self.name}] {title}: {status}",
            blocks=blocks,
        )


class BotRegistry:
    """
    Registry of all Paradise City building bots.

    Manages token loading and provides unified interface.
    """

    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger("paradise.slack.bots")
        self._bots: dict[str, BuildingBot] = {}
        self._fallback_token: Optional[str] = None
        self._channel_cache: dict[str, str] = {}  # name -> id cache
        self._load_tokens()

    def _load_tokens(self):
        """Load bot tokens from environment."""
        # Load from secrets file first
        secrets_file = Path.home() / ".secrets" / "MASTER_KEYS.env"
        env_vars = {}

        if secrets_file.exists():
            for line in secrets_file.read_text().splitlines():
                if "=" in line and not line.startswith("#"):
                    key, _, value = line.partition("=")
                    key = key.strip()
                    # Handle 'export VAR=value' format
                    if key.startswith("export "):
                        key = key[7:]  # Remove 'export ' prefix
                    value = value.strip().strip('"').strip("'")
                    env_vars[key] = value

        # Also check environment
        env_vars.update(os.environ)

        # Load fallback token (user token for buildings without bots)
        self._fallback_token = env_vars.get("SLACK_MCP_XOXP_TOKEN")

        # Create bots for each building
        for building, config in BUILDING_CONFIGS.items():
            token = env_vars.get(config["env_var"])

            self._bots[building] = BuildingBot(
                building=building,
                name=config["name"],
                emoji=config["emoji"],
                default_channel=config["default_channel"],
                annex_channel=config.get("annex_channel", config["default_channel"]),
                annex=config.get("annex", ""),
                token=token,
            )

            if token:
                self.logger.info(f"Loaded bot for {building}")

    def get_bot(self, building: str) -> Optional[BuildingBot]:
        """Get bot for a specific building."""
        return self._bots.get(building.lower())

    def get_enabled_bots(self) -> list[BuildingBot]:
        """Get all bots with valid tokens."""
        return [bot for bot in self._bots.values() if bot.enabled]

    def _resolve_channel(self, channel: str, client: WebClient) -> str:
        """Resolve channel name to ID. Returns original if already an ID or not found."""
        # If it doesn't start with #, assume it's already an ID
        if not channel.startswith("#"):
            return channel

        channel_name = channel.lstrip("#")

        # Check cache
        if channel_name in self._channel_cache:
            return self._channel_cache[channel_name]

        # Fetch and cache public channels (private requires groups:read scope)
        try:
            result = client.conversations_list(types="public_channel")
            if result["ok"]:
                for c in result["channels"]:
                    self._channel_cache[c["name"]] = c["id"]

            return self._channel_cache.get(channel_name, channel)
        except SlackApiError as e:
            self.logger.error(f"Failed to list channels: {e}")
            return channel

    def send(
        self,
        building: str,
        channel: str,
        text: str,
        blocks: Optional[list[dict]] = None,
    ) -> Optional[str]:
        """
        Send message as a building's bot.

        Falls back to user token with building prefix if no bot token.
        """
        bot = self.get_bot(building)

        if bot and bot.enabled:
            return bot.send_message(channel, text, blocks)

        # Fallback: use user token with prefix
        if self._fallback_token:
            config = BUILDING_CONFIGS.get(building.lower(), {})
            emoji = config.get("emoji", ":building_construction:")
            name = config.get("name", building.title())

            prefixed_text = f"{emoji} *{name}*: {text}"

            try:
                client = WebClient(token=self._fallback_token)

                # Resolve channel name to ID
                channel_id = self._resolve_channel(channel, client)

                result = client.chat_postMessage(
                    channel=channel_id,
                    text=prefixed_text,
                    blocks=blocks,
                )
                return result["ts"] if result["ok"] else None
            except SlackApiError as e:
                self.logger.error(f"Fallback send failed: {e}")

        return None

    def status(self) -> dict:
        """Get status of all bots."""
        return {
            building: {
                "enabled": bot.enabled,
                "name": bot.name,
                "emoji": bot.emoji,
                "annex": bot.annex,
                "default_channel": bot.default_channel,
                "annex_channel": bot.annex_channel,
            }
            for building, bot in self._bots.items()
        }

    def get_channel_for_message_type(
        self, building: str, message_type: str = "default"
    ) -> str:
        """
        Get the appropriate channel for a message type.

        Args:
            building: The building sending the message
            message_type: Type of message:
                - "default": Building's default channel
                - "annex": Annex-level discussion
                - "system": City-wide alerts (#paradise-city)
                - "control": Control Tower monitoring (#control-tower)
                - "escalation": Goes to #control-tower

        Returns:
            Channel name
        """
        bot = self.get_bot(building)
        if not bot:
            return SYSTEM_CHANNEL

        if message_type == "annex":
            return bot.annex_channel
        elif message_type == "system":
            return SYSTEM_CHANNEL
        elif message_type in ("control", "escalation"):
            return CONTROL_CHANNEL
        else:
            return bot.default_channel

    def send_to_annex(
        self,
        building: str,
        text: str,
        blocks: Optional[list[dict]] = None,
    ) -> Optional[str]:
        """Send message to the building's annex channel."""
        channel = self.get_channel_for_message_type(building, "annex")
        return self.send(building, channel, text, blocks)

    def send_to_system(
        self,
        building: str,
        text: str,
        blocks: Optional[list[dict]] = None,
    ) -> Optional[str]:
        """Send message to the main #paradise-city system channel."""
        return self.send(building, SYSTEM_CHANNEL, text, blocks)

    def send_escalation(
        self,
        building: str,
        text: str,
        blocks: Optional[list[dict]] = None,
    ) -> Optional[str]:
        """Send escalation to #control-tower."""
        return self.send(building, CONTROL_CHANNEL, text, blocks)

    def broadcast_to_annex(
        self,
        annex: str,
        text: str,
        sender: str = "controltower",
        blocks: Optional[list[dict]] = None,
    ) -> Optional[str]:
        """
        Broadcast a message to an entire annex.

        Args:
            annex: Annex name (command, factory, qa, commons)
            text: Message text
            sender: Building sending the message (default: controltower)
            blocks: Optional Block Kit blocks

        Returns:
            Message timestamp or None
        """
        channel = ANNEX_CHANNELS.get(annex, SYSTEM_CHANNEL)
        return self.send(sender, channel, text, blocks)

    def get_all_channels(self) -> dict:
        """Get all Paradise City Slack channels."""
        return {
            "system": SYSTEM_CHANNEL,
            "control": CONTROL_CHANNEL,
            "annexes": ANNEX_CHANNELS,
        }


# Singleton registry
_registry: Optional[BotRegistry] = None


def get_registry() -> BotRegistry:
    """Get singleton BotRegistry instance."""
    global _registry
    if _registry is None:
        _registry = BotRegistry()
    return _registry


def get_building_bot(building: str) -> Optional[BuildingBot]:
    """Get bot for a specific building."""
    return get_registry().get_bot(building)


def get_channel_for_building(building: str) -> str:
    """
    Map building name to its Slack channel.

    Args:
        building: Building name (e.g., "factory", "controltower")

    Returns:
        Channel name (e.g., "#factory-annex", "#control-tower")

    The channel can be overridden via environment variable:
        PARADISE_CHANNEL_FACTORY=#custom-factory
    """
    building_lower = building.lower()

    # Check for environment variable override
    env_var = f"PARADISE_CHANNEL_{building_lower.upper()}"
    env_override = os.environ.get(env_var)
    if env_override:
        # Ensure channel starts with #
        return env_override if env_override.startswith("#") else f"#{env_override}"

    # Get from building config
    config = BUILDING_CONFIGS.get(building_lower)
    if config:
        return config["default_channel"]

    # Fallback to system channel
    return SYSTEM_CHANNEL


def get_channel_config() -> dict[str, str]:
    """
    Get all building→channel mappings.

    Returns:
        Dict mapping building name to channel name

    Example:
        {
            "factory": "#factory-annex",
            "controltower": "#control-tower",
            ...
        }
    """
    config = {}

    for building in BUILDING_CONFIGS:
        config[building] = get_channel_for_building(building)

    return config


def send_building_notification(
    building: str,
    message: str,
    urgency: str = "normal"
) -> bool:
    """
    Send notification to the correct channel for a building.

    Args:
        building: Building name (e.g., "factory", "controltower")
        message: Message text to send
        urgency: Message urgency level:
            - "normal": Send to building's default channel
            - "high": Send to building's annex channel
            - "critical": Send to #control-tower
            - "system": Send to #paradise-city

    Returns:
        True if message was sent successfully, False otherwise

    Example:
        send_building_notification("factory", "Task completed", urgency="normal")
        send_building_notification("factory", "Critical failure!", urgency="critical")
    """
    registry = get_registry()

    # Determine target channel based on urgency
    if urgency == "critical":
        channel = CONTROL_CHANNEL
    elif urgency == "system":
        channel = SYSTEM_CHANNEL
    elif urgency == "high":
        channel = registry.get_channel_for_message_type(building, "annex")
    else:  # normal
        channel = get_channel_for_building(building)

    # Send message
    ts = registry.send(building, channel, message)

    return ts is not None


def main():
    """CLI for bot registry."""
    import argparse

    parser = argparse.ArgumentParser(description="Paradise City Slack Bot Registry")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status command
    subparsers.add_parser("status", help="Show bot status")

    # test command
    test_parser = subparsers.add_parser("test", help="Test a bot")
    test_parser.add_argument("building", help="Building name")
    test_parser.add_argument("--channel", help="Channel (defaults to building's default)")

    # send command
    send_parser = subparsers.add_parser("send", help="Send a message")
    send_parser.add_argument("building", help="Building name")
    send_parser.add_argument("message", help="Message text")
    send_parser.add_argument("--channel", help="Channel (defaults to building's default)")

    args = parser.parse_args()
    registry = get_registry()

    if args.command == "status":
        status = registry.status()
        print("Paradise City Bot Registry")
        print("-" * 40)

        enabled = [b for b, s in status.items() if s["enabled"]]
        disabled = [b for b, s in status.items() if not s["enabled"]]

        print(f"\nEnabled ({len(enabled)}):")
        for b in enabled:
            s = status[b]
            print(f"  {s['emoji']} {s['name']} ({b})")

        print(f"\nDisabled ({len(disabled)}):")
        for b in disabled:
            s = status[b]
            env_var = BUILDING_CONFIGS[b]["env_var"]
            print(f"  {s['emoji']} {s['name']} - needs {env_var}")

        print(f"\nFallback token: {'configured' if registry._fallback_token else 'missing'}")

    elif args.command == "test":
        bot = registry.get_bot(args.building)
        if not bot:
            print(f"Unknown building: {args.building}")
            return

        # Use building's default channel if not specified
        channel = args.channel or bot.default_channel
        print(f"Testing {bot.name} -> {channel}")

        ts = bot.send_status(
            channel=channel,
            title="Bot Test",
            status="completed",
            details={"building": args.building, "test": "successful"},
        )

        if ts:
            print(f"Test message sent: {ts}")
        else:
            print("Bot not enabled, trying fallback...")
            ts = registry.send(args.building, channel, "Bot test via fallback")
            if ts:
                print(f"Fallback message sent: {ts}")
            else:
                print("Failed to send message")

    elif args.command == "send":
        bot = registry.get_bot(args.building)
        channel = args.channel or (bot.default_channel if bot else SYSTEM_CHANNEL)
        ts = registry.send(args.building, channel, args.message)
        if ts:
            print(f"Message sent: {ts}")
        else:
            print("Failed to send message")


if __name__ == "__main__":
    main()
