#!/usr/bin/env python3
"""
RepairShop Daemon - Processes diagnostic requests from TestTrack.

Listens for failed test handoffs from TestTrack and processes them
through the diagnostic engine. Reports results back via Postal.

Usage:
    python daemon.py            # Run continuously
    python daemon.py --once     # Process once and exit
    python daemon.py --interval 10  # Custom poll interval
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

POSTAL_ROOT = Path.home() / ".autonomous" / "paradise-city" / "postal"
INBOX = POSTAL_ROOT / "inbox" / "repairshop"


class RepairShopDaemon:
    """Daemon that processes RepairShop diagnostic requests."""

    def __init__(self):
        """Initialize the daemon."""
        INBOX.mkdir(parents=True, exist_ok=True)
        self._engine = None

    @property
    def engine(self):
        """Lazily load the DiagnosticEngine."""
        if self._engine is None:
            from .core import DiagnosticEngine
            self._engine = DiagnosticEngine()
        return self._engine

    def process_inbox(self) -> int:
        """
        Process all messages in inbox.

        Returns:
            Number of messages processed
        """
        processed = 0
        for msg_file in INBOX.glob("*.json"):
            try:
                msg = json.loads(msg_file.read_text())
                self.handle_message(msg)
                # Mark handoff as delivered in Postal tracking
                self._deliver_handoff(msg.get("handoff_id"))
                msg_file.unlink()  # Remove after processing
                processed += 1
            except Exception as e:
                print(f"Error processing {msg_file}: {e}")
        return processed

    def handle_message(self, msg: dict) -> None:
        """
        Handle a single diagnostic request from TestTrack.

        Args:
            msg: The postal message
        """
        payload = msg.get("payload", {})
        context = msg.get("context", {})
        ticket_id = payload.get("ticket_id")
        source = context.get("source")
        reason = context.get("reason")

        # Only process test failures from TestTrack
        if source != "testtrack" or reason != "test_failed":
            print(f"Skipping non-test-failure message: {source}/{reason}")
            return

        # Extract error information
        error_type = payload.get("error_type", "unknown")
        error_message = payload.get("error_summary", payload.get("output", "Unknown error")[:500])
        stack_trace = payload.get("output")

        print(f"Processing diagnostic case for ticket {ticket_id}: {error_type}")

        # Create diagnostic case
        case_id = self.engine.intake(
            ticket_id=ticket_id,
            error_message=error_message,
            error_type=error_type,
            stack_trace=stack_trace,
        )

        # Auto-diagnose
        case = self.engine.diagnose(case_id)
        print(f"  Diagnosed case {case_id}: severity={case.severity}")

        # Generate fix recommendation
        self.engine.recommend_fix(case_id)
        print(f"  Generated fix recommendation for {case_id}")

        # Note: The fix needs to be applied and verified before sending back to Factory.
        # The verify() method in DiagnosticEngine._on_fix_verified() handles the Postal
        # handoff back to Factory once a fix is verified.

    def _deliver_handoff(self, handoff_id: str) -> None:
        """
        Mark a postal handoff as delivered.

        Args:
            handoff_id: The handoff ID to mark as delivered
        """
        if not handoff_id:
            return
        try:
            from postal.postal import PostalService
            postal = PostalService()
            postal.deliver(handoff_id)
        except Exception as e:
            print(f"Warning: Could not deliver handoff {handoff_id}: {e}")

    def run(self, interval: int = 5, max_iterations: Optional[int] = None) -> None:
        """
        Run the daemon continuously.

        Args:
            interval: Seconds between inbox checks
            max_iterations: Max iterations before stopping (None = forever)
        """
        print("RepairShop Daemon starting...")
        iterations = 0

        while True:
            processed = self.process_inbox()
            if processed:
                print(f"Processed {processed} diagnostic requests")

            iterations += 1
            if max_iterations and iterations >= max_iterations:
                print(f"Reached max iterations ({max_iterations})")
                break

            time.sleep(interval)


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="RepairShop Daemon")
    parser.add_argument("--interval", type=int, default=5, help="Poll interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run once and exit")

    args = parser.parse_args()

    daemon = RepairShopDaemon()

    if args.once:
        processed = daemon.process_inbox()
        print(f"Processed {processed} requests")
    else:
        daemon.run(interval=args.interval)


if __name__ == "__main__":
    main()
