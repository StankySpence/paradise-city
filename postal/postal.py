#!/usr/bin/env python3
"""
Paradise City Postal Service - Cross-Building Handoffs

USAGE:
    # As library
    from postal import PostalService, Handoff, HandoffStatus

    postal = PostalService()
    handoff_id = postal.send("factory", "repairshop", "TKT-001", {"bug": "auth"})
    status = postal.track(handoff_id)
    postal.deliver(handoff_id)

    # CLI
    python postal.py send factory repairshop --item TKT-001 --payload '{"bug": "auth"}'
    python postal.py track H-2026-001
    python postal.py pending --building factory
    python postal.py deliver H-2026-001
    python postal.py fail H-2026-001 --error "Building offline"
    python postal.py routes
"""

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional
import secrets

try:
    from .routes import is_valid_route, get_destinations, get_all_buildings, VALID_ROUTES
except ImportError:
    from routes import is_valid_route, get_destinations, get_all_buildings, VALID_ROUTES


class HandoffStatus(Enum):
    """Status of a handoff."""

    QUEUED = "queued"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    FAILED = "failed"


@dataclass
class Handoff:
    """A handoff between buildings."""

    handoff_id: str
    source_building: str
    destination_building: str
    work_item_id: str
    payload: dict
    context: dict
    priority: str  # "urgent", "normal", "low"
    status: HandoffStatus
    created_at: datetime
    delivered_at: Optional[datetime] = None
    error: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "handoff_id": self.handoff_id,
            "source_building": self.source_building,
            "destination_building": self.destination_building,
            "work_item_id": self.work_item_id,
            "payload": self.payload,
            "context": self.context,
            "priority": self.priority,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "delivered_at": self.delivered_at.isoformat()
            if self.delivered_at
            else None,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Handoff":
        """Create from dictionary."""
        return cls(
            handoff_id=data["handoff_id"],
            source_building=data["source_building"],
            destination_building=data["destination_building"],
            work_item_id=data["work_item_id"],
            payload=data.get("payload", {}),
            context=data.get("context", {}),
            priority=data.get("priority", "normal"),
            status=HandoffStatus(data["status"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            delivered_at=(
                datetime.fromisoformat(data["delivered_at"])
                if data.get("delivered_at")
                else None
            ),
            error=data.get("error"),
        )


class PostalService:
    """
    Cross-building handoff service.

    Manages the flow of work items between Paradise City buildings
    with tracking and status management.
    """

    DEFAULT_POSTAL_DIR = Path.home() / ".autonomous" / "paradise-city" / "postal"

    def __init__(self, postal_dir: Optional[Path] = None):
        """
        Initialize the postal service.

        Args:
            postal_dir: Base directory for postal data. Defaults to
                       ~/.autonomous/paradise-city/postal/
        """
        self.postal_dir = Path(postal_dir) if postal_dir else self.DEFAULT_POSTAL_DIR
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Create required directories if they don't exist."""
        dirs = [
            self.postal_dir / "outbox",
            self.postal_dir / "inbox",
            self.postal_dir / "tracking",
        ]

        # Create inbox subdirectories for each building
        for building in get_all_buildings():
            dirs.append(self.postal_dir / "inbox" / building)

        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def _generate_handoff_id(self) -> str:
        """Generate a unique handoff ID."""
        now = datetime.now(timezone.utc)
        # Use secrets for unique suffix
        suffix = secrets.token_hex(4)
        return f"H-{now.strftime('%Y%m%d')}-{suffix}"

    def _get_tracking_path(self, handoff_id: str) -> Path:
        """Get the path to a handoff's tracking file."""
        return self.postal_dir / "tracking" / f"{handoff_id}.json"

    def _save_handoff(self, handoff: Handoff) -> None:
        """Save handoff to tracking directory."""
        path = self._get_tracking_path(handoff.handoff_id)
        # Atomic write
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(handoff.to_dict(), indent=2))
        tmp_path.rename(path)

    def _load_handoff(self, handoff_id: str) -> Optional[Handoff]:
        """Load handoff from tracking directory."""
        path = self._get_tracking_path(handoff_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text())
        return Handoff.from_dict(data)

    def send(
        self,
        source: str,
        destination: str,
        work_item_id: str,
        payload: dict,
        context: Optional[dict] = None,
        priority: str = "normal",
    ) -> str:
        """
        Create a handoff from one building to another.

        Args:
            source: Source building name
            destination: Destination building name
            work_item_id: ID of the work item being handed off
            payload: The actual data being sent
            context: Additional context for the recipient
            priority: "urgent", "normal", or "low"

        Returns:
            handoff_id: Unique ID for tracking

        Raises:
            ValueError: If route is invalid or priority is invalid
        """
        source = source.lower()
        destination = destination.lower()

        # Validate route
        if not self.validate_route(source, destination):
            raise ValueError(
                f"Invalid route: {source} -> {destination}. "
                f"Valid destinations from {source}: {get_destinations(source)}"
            )

        # Validate priority
        if priority not in ("urgent", "normal", "low"):
            raise ValueError(
                f"Invalid priority: {priority}. Must be urgent, normal, or low."
            )

        # Create handoff
        handoff_id = self._generate_handoff_id()
        handoff = Handoff(
            handoff_id=handoff_id,
            source_building=source,
            destination_building=destination,
            work_item_id=work_item_id,
            payload=payload,
            context=context or {},
            priority=priority,
            status=HandoffStatus.QUEUED,
            created_at=datetime.now(timezone.utc),
        )

        # Save to tracking
        self._save_handoff(handoff)

        # Create outbox entry
        outbox_path = self.postal_dir / "outbox" / f"{handoff_id}.json"
        outbox_path.write_text(json.dumps(handoff.to_dict(), indent=2))

        # Create inbox entry for destination
        inbox_path = self.postal_dir / "inbox" / destination / f"{handoff_id}.json"
        inbox_path.parent.mkdir(parents=True, exist_ok=True)
        inbox_path.write_text(json.dumps(handoff.to_dict(), indent=2))

        return handoff_id

    def deliver(self, handoff_id: str) -> bool:
        """
        Mark a handoff as delivered.

        Args:
            handoff_id: ID of the handoff

        Returns:
            True if successful, False if handoff not found or already completed
        """
        handoff = self._load_handoff(handoff_id)
        if not handoff:
            return False

        if handoff.status in (HandoffStatus.DELIVERED, HandoffStatus.FAILED):
            return False

        handoff.status = HandoffStatus.DELIVERED
        handoff.delivered_at = datetime.now(timezone.utc)
        self._save_handoff(handoff)

        # Clean up outbox
        outbox_path = self.postal_dir / "outbox" / f"{handoff_id}.json"
        if outbox_path.exists():
            outbox_path.unlink()

        # Clean up inbox
        inbox_path = (
            self.postal_dir
            / "inbox"
            / handoff.destination_building
            / f"{handoff_id}.json"
        )
        if inbox_path.exists():
            inbox_path.unlink()

        return True

    def fail(self, handoff_id: str, error: str) -> bool:
        """
        Mark a handoff as failed.

        Args:
            handoff_id: ID of the handoff
            error: Error message describing the failure

        Returns:
            True if successful, False if handoff not found or already completed
        """
        handoff = self._load_handoff(handoff_id)
        if not handoff:
            return False

        if handoff.status in (HandoffStatus.DELIVERED, HandoffStatus.FAILED):
            return False

        handoff.status = HandoffStatus.FAILED
        handoff.error = error
        self._save_handoff(handoff)

        # Clean up outbox
        outbox_path = self.postal_dir / "outbox" / f"{handoff_id}.json"
        if outbox_path.exists():
            outbox_path.unlink()

        # Clean up inbox
        inbox_path = (
            self.postal_dir
            / "inbox"
            / handoff.destination_building
            / f"{handoff_id}.json"
        )
        if inbox_path.exists():
            inbox_path.unlink()

        return True

    def track(self, handoff_id: str) -> Optional[Handoff]:
        """
        Get the current status of a handoff.

        Args:
            handoff_id: ID of the handoff

        Returns:
            Handoff object or None if not found
        """
        return self._load_handoff(handoff_id)

    def pending(self, building: Optional[str] = None) -> list[Handoff]:
        """
        List pending handoffs.

        Args:
            building: If provided, only show handoffs for this building's inbox.
                     If None, shows all pending handoffs.

        Returns:
            List of pending Handoff objects
        """
        handoffs = []

        if building:
            # Check specific building's inbox
            building = building.lower()
            inbox_dir = self.postal_dir / "inbox" / building
            if inbox_dir.exists():
                for path in inbox_dir.glob("*.json"):
                    data = json.loads(path.read_text())
                    handoffs.append(Handoff.from_dict(data))
        else:
            # Check all tracking files for non-completed handoffs
            tracking_dir = self.postal_dir / "tracking"
            if tracking_dir.exists():
                for path in tracking_dir.glob("*.json"):
                    data = json.loads(path.read_text())
                    status = HandoffStatus(data["status"])
                    if status not in (HandoffStatus.DELIVERED, HandoffStatus.FAILED):
                        handoffs.append(Handoff.from_dict(data))

        # Sort by priority (urgent first) then by created_at
        priority_order = {"urgent": 0, "normal": 1, "low": 2}
        handoffs.sort(key=lambda h: (priority_order.get(h.priority, 1), h.created_at))

        return handoffs

    def receive(self, building: str) -> list[Handoff]:
        """
        Receive pending handoffs for a building.

        Alias for pending(building) - checks the building's inbox
        for handoffs waiting to be processed.

        Args:
            building: Building name to check inbox for

        Returns:
            List of pending Handoff objects for this building
        """
        return self.pending(building)

    def validate_route(self, source: str, destination: str) -> bool:
        """
        Check if a route between buildings is valid.

        Args:
            source: Source building name
            destination: Destination building name

        Returns:
            True if route is valid
        """
        return is_valid_route(source, destination)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Paradise City Postal Service - Cross-Building Handoffs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s send factory repairshop --item TKT-001 --payload '{"bug": "auth"}'
  %(prog)s track H-20260123-abcd1234
  %(prog)s pending --building factory
  %(prog)s deliver H-20260123-abcd1234
  %(prog)s fail H-20260123-abcd1234 --error "Building offline"
  %(prog)s routes
  %(prog)s routes --from factory
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # send command
    send_parser = subparsers.add_parser(
        "send", help="Send a handoff to another building"
    )
    send_parser.add_argument("source", help="Source building")
    send_parser.add_argument("destination", help="Destination building")
    send_parser.add_argument("--item", "-i", required=True, help="Work item ID")
    send_parser.add_argument("--payload", "-p", default="{}", help="JSON payload")
    send_parser.add_argument("--context", "-c", default="{}", help="JSON context")
    send_parser.add_argument(
        "--priority",
        default="normal",
        choices=["urgent", "normal", "low"],
        help="Priority level",
    )

    # track command
    track_parser = subparsers.add_parser("track", help="Track a handoff status")
    track_parser.add_argument("handoff_id", help="Handoff ID to track")

    # pending command
    pending_parser = subparsers.add_parser("pending", help="List pending handoffs")
    pending_parser.add_argument(
        "--building", "-b", help="Filter by destination building"
    )

    # deliver command
    deliver_parser = subparsers.add_parser("deliver", help="Mark handoff as delivered")
    deliver_parser.add_argument("handoff_id", help="Handoff ID to deliver")

    # fail command
    fail_parser = subparsers.add_parser("fail", help="Mark handoff as failed")
    fail_parser.add_argument("handoff_id", help="Handoff ID")
    fail_parser.add_argument("--error", "-e", required=True, help="Error message")

    # routes command
    routes_parser = subparsers.add_parser("routes", help="Show valid routes")
    routes_parser.add_argument(
        "--from", dest="from_building", help="Show routes from building"
    )

    args = parser.parse_args()
    postal = PostalService()

    if args.command == "send":
        try:
            payload = json.loads(args.payload)
            context = json.loads(args.context)
            handoff_id = postal.send(
                source=args.source,
                destination=args.destination,
                work_item_id=args.item,
                payload=payload,
                context=context,
                priority=args.priority,
            )
            print(f"Handoff created: {handoff_id}")
            print(f"  From: {args.source}")
            print(f"  To: {args.destination}")
            print(f"  Item: {args.item}")
            print(f"  Priority: {args.priority}")
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON - {e}", file=sys.stderr)
            sys.exit(1)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "track":
        handoff = postal.track(args.handoff_id)
        if handoff:
            print(json.dumps(handoff.to_dict(), indent=2))
        else:
            print(f"Handoff not found: {args.handoff_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "pending":
        handoffs = postal.pending(args.building)
        if handoffs:
            for h in handoffs:
                priority_marker = {"urgent": "!", "normal": "-", "low": "."}
                marker = priority_marker.get(h.priority, "-")
                print(
                    f"[{marker}] {h.handoff_id}: {h.source_building} -> {h.destination_building}"
                )
                print(f"    Item: {h.work_item_id}")
                print(f"    Status: {h.status.value}")
                print(f"    Created: {h.created_at.isoformat()}")
                print()
        else:
            building_msg = f" for {args.building}" if args.building else ""
            print(f"No pending handoffs{building_msg}")

    elif args.command == "deliver":
        if postal.deliver(args.handoff_id):
            print(f"Delivered: {args.handoff_id}")
        else:
            print(f"Failed to deliver: {args.handoff_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "fail":
        if postal.fail(args.handoff_id, args.error):
            print(f"Marked as failed: {args.handoff_id}")
            print(f"  Error: {args.error}")
        else:
            print(f"Failed to mark as failed: {args.handoff_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "routes":
        if args.from_building:
            building = args.from_building.lower()
            dests = get_destinations(building)
            if dests:
                print(f"Routes from {building}:")
                for dest in sorted(dests):
                    print(f"  -> {dest}")
            else:
                print(f"No routes from {building} (unknown building?)")
        else:
            print("Valid Routes:")
            print("-" * 40)
            for source in sorted(VALID_ROUTES.keys()):
                dests = get_destinations(source)
                print(f"{source}:")
                for dest in sorted(dests):
                    print(f"  -> {dest}")
                print()


if __name__ == "__main__":
    main()
