#!/usr/bin/env python3
from __future__ import annotations
"""
Postal Inbox Daemon — Process messages from ~/.autonomous/paradise-city/postal/inbox/

Scans the inbox directory for JSON message files, processes them,
routes to appropriate channels, then archives processed messages.

MESSAGE FORMAT:
    {
        "message_id": "MSG-123",
        "from": "factory",
        "to": "postal",
        "subject": "Escalation required",
        "body": "Human approval needed for ticket TKT-123",
        "urgency": "high",
        "timestamp": "2026-02-13T12:00:00Z"
    }

USAGE:
    # Process all pending messages once
    python -m postal.inbox_daemon scan

    # Process a specific message
    python -m postal.inbox_daemon process MSG-123.json

    # Run as daemon (poll every 30s)
    python -m postal.inbox_daemon daemon

    # Run as daemon with custom interval
    python -m postal.inbox_daemon daemon --interval 60
"""

import argparse
import json
import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger("paradise.postal.inbox_daemon")


class InboxDaemon:
    """Process machine messages from postal inbox directory."""

    INBOX_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "inbox"
    ARCHIVE_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "archive"

    def __init__(self):
        """Initialize daemon and create directories."""
        self.inbox = self.INBOX_PATH
        self.archive = self.ARCHIVE_PATH

        # Create directories
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.archive.mkdir(parents=True, exist_ok=True)

        # Lazy-load routing components
        self._slack = None
        self._grid = None

        logger.info(f"InboxDaemon initialized (inbox: {self.inbox})")

    def _load_slack(self):
        """Lazy-load Slack channel."""
        if self._slack is None:
            try:
                from postal.slack_channel import SlackChannel
                self._slack = SlackChannel()
                logger.info("SlackChannel loaded")
            except ImportError as e:
                logger.warning(f"SlackChannel not available: {e}")
            except Exception as e:
                logger.warning(f"Failed to load SlackChannel: {e}")
        return self._slack

    def _load_grid(self):
        """Lazy-load Grid."""
        if self._grid is None:
            try:
                from controltower.grid import get_grid
                self._grid = get_grid()
                logger.info("Grid loaded")
            except ImportError as e:
                logger.warning(f"Grid not available: {e}")
            except Exception as e:
                logger.warning(f"Failed to load Grid: {e}")
        return self._grid

    def scan(self) -> list[Path]:
        """
        Scan inbox for unprocessed messages.

        Returns:
            List of message file paths
        """
        try:
            messages = sorted(
                self.inbox.glob("*.json"),
                key=lambda p: p.stat().st_mtime
            )
            logger.info(f"Found {len(messages)} messages in inbox")
            return messages
        except Exception as e:
            logger.error(f"Failed to scan inbox: {e}")
            return []

    def process_message(self, filepath: Path) -> bool:
        """
        Process a single message file.

        Args:
            filepath: Path to message JSON file

        Returns:
            True if successfully processed
        """
        try:
            # Read message
            with open(filepath) as f:
                message = json.load(f)

            message_id = message.get("message_id", filepath.stem)
            from_building = message.get("from", "unknown")
            to_building = message.get("to", "postal")
            subject = message.get("subject", "No subject")
            body = message.get("body", "")
            urgency = message.get("urgency", "normal")

            logger.info(f"Processing message {message_id} from {from_building}")

            # Route based on urgency and content
            if urgency in ["high", "critical"]:
                self._route_urgent(message_id, from_building, subject, body, urgency)
            else:
                self._route_normal(message_id, from_building, subject, body, urgency)

            # Archive the message
            self.archive_message(filepath)

            logger.info(f"Successfully processed {message_id}")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {filepath}: {e}")
            # Archive malformed messages with error suffix
            self._archive_error(filepath, f"invalid_json_{e}")
            return False

        except Exception as e:
            logger.error(f"Failed to process {filepath}: {e}")
            return False

    def _route_urgent(self, message_id: str, from_building: str, subject: str, body: str, urgency: str):
        """Route urgent message to multiple channels."""
        message_text = (
            f"🚨 Urgent message from {from_building}\n"
            f"ID: {message_id}\n"
            f"Subject: {subject}\n\n"
            f"{body}"
        )

        # Try Slack
        slack = self._load_slack()
        if slack:
            try:
                slack.send_alert(
                    f"#paradise-{from_building}",
                    message_text,
                    "critical" if urgency == "critical" else "warning"
                )
                logger.info(f"Sent urgent message to Slack: {message_id}")
            except Exception as e:
                logger.error(f"Failed to send to Slack: {e}")

        # Also print to stdout
        print(f"\n{'='*60}")
        print(message_text)
        print('='*60 + "\n")

        # Publish to Grid if available
        grid = self._load_grid()
        if grid:
            try:
                grid.publish_sync(
                    "postal.message.urgent",
                    {
                        "message_id": message_id,
                        "from": from_building,
                        "subject": subject,
                        "urgency": urgency,
                    },
                    source="postal"
                )
            except Exception as e:
                logger.error(f"Failed to publish to Grid: {e}")

    def _route_normal(self, message_id: str, from_building: str, subject: str, body: str, urgency: str):
        """Route normal message to standard channels."""
        message_text = (
            f"📬 Message from {from_building}\n"
            f"ID: {message_id}\n"
            f"Subject: {subject}\n\n"
            f"{body}"
        )

        # Try Slack
        slack = self._load_slack()
        if slack:
            try:
                slack.send_alert(
                    f"#paradise-{from_building}",
                    message_text,
                    "info"
                )
                logger.info(f"Sent message to Slack: {message_id}")
            except Exception as e:
                logger.error(f"Failed to send to Slack: {e}")

        # Log to file
        self._log_message(message_id, from_building, subject, body, urgency)

        # Publish to Grid if available
        grid = self._load_grid()
        if grid:
            try:
                grid.publish_sync(
                    "postal.message.received",
                    {
                        "message_id": message_id,
                        "from": from_building,
                        "subject": subject,
                        "urgency": urgency,
                    },
                    source="postal"
                )
            except Exception as e:
                logger.error(f"Failed to publish to Grid: {e}")

    def _log_message(self, message_id: str, from_building: str, subject: str, body: str, urgency: str):
        """Log processed message to file."""
        try:
            log_dir = Path.home() / ".autonomous" / "paradise-city" / "postal" / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)

            log_file = log_dir / "processed_messages.jsonl"
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message_id": message_id,
                "from": from_building,
                "subject": subject,
                "body": body,
                "urgency": urgency,
            }

            with open(log_file, "a") as f:
                f.write(json.dumps(entry) + "\n")

        except Exception as e:
            logger.error(f"Failed to log message: {e}")

    def archive_message(self, filepath: Path):
        """
        Move processed message to archive.

        Args:
            filepath: Path to message file
        """
        try:
            # Create date-based archive subdirectory
            today = datetime.now().strftime("%Y-%m-%d")
            archive_dir = self.archive / today
            archive_dir.mkdir(parents=True, exist_ok=True)

            # Move file
            dest = archive_dir / filepath.name
            shutil.move(str(filepath), str(dest))

            logger.info(f"Archived {filepath.name} to {archive_dir}")

        except Exception as e:
            logger.error(f"Failed to archive {filepath}: {e}")

    def _archive_error(self, filepath: Path, error_suffix: str):
        """Archive a malformed message with error suffix."""
        try:
            error_dir = self.archive / "errors"
            error_dir.mkdir(parents=True, exist_ok=True)

            dest = error_dir / f"{filepath.stem}_{error_suffix}.json"
            shutil.move(str(filepath), str(dest))

            logger.info(f"Archived error file to {dest}")

        except Exception as e:
            logger.error(f"Failed to archive error file {filepath}: {e}")

    def run_once(self) -> int:
        """
        Process all pending messages.

        Returns:
            Count of messages processed
        """
        messages = self.scan()
        processed = 0

        for message_file in messages:
            if self.process_message(message_file):
                processed += 1

        logger.info(f"Processed {processed}/{len(messages)} messages")
        return processed

    def run_daemon(self, interval_seconds: int = 30):
        """
        Run continuously, polling inbox at interval.

        Args:
            interval_seconds: Seconds between scans
        """
        logger.info(f"Starting inbox daemon (interval: {interval_seconds}s)")

        try:
            while True:
                try:
                    count = self.run_once()
                    if count > 0:
                        logger.info(f"Processed {count} messages")
                except Exception as e:
                    logger.error(f"Error in daemon loop: {e}")

                time.sleep(interval_seconds)

        except KeyboardInterrupt:
            logger.info("Daemon stopped by user")


def main():
    """CLI for inbox daemon."""
    parser = argparse.ArgumentParser(description="Postal Inbox Daemon")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # scan command
    subparsers.add_parser("scan", help="Scan inbox for messages")

    # process command
    process_parser = subparsers.add_parser("process", help="Process a specific message")
    process_parser.add_argument("filename", help="Message filename")

    # daemon command
    daemon_parser = subparsers.add_parser("daemon", help="Run as daemon")
    daemon_parser.add_argument("--interval", "-i", type=int, default=30, help="Poll interval in seconds")
    daemon_parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()

    # Set up logging
    log_level = logging.DEBUG if args.command == "daemon" and getattr(args, "verbose", False) else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    daemon = InboxDaemon()

    if args.command == "scan":
        messages = daemon.scan()
        print(f"Found {len(messages)} messages in inbox:")
        for msg in messages:
            print(f"  - {msg.name}")

    elif args.command == "process":
        filepath = daemon.inbox / args.filename
        if not filepath.exists():
            print(f"Error: {filepath} not found")
            return 1

        success = daemon.process_message(filepath)
        if success:
            print(f"Successfully processed {args.filename}")
        else:
            print(f"Failed to process {args.filename}")
            return 1

    elif args.command == "daemon":
        print(f"Starting inbox daemon (interval: {args.interval}s)")
        print("Press Ctrl+C to stop")
        daemon.run_daemon(args.interval)


if __name__ == "__main__":
    main()
