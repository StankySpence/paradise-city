#!/usr/bin/env python3
"""
City Registry - City-Wide Work Registration for Paradise City

Manages the central registry of all work items across all buildings.
Provides a unified view of work status city-wide.

USAGE:
    # As library
    from registry import CityRegistry, WorkItem

    registry = CityRegistry()
    registry.register(WorkItem(
        id="TKT-001",
        building="kitchen",
        type="ticket",
        status="active",
        priority="high",
        description="Fix auth bug"
    ))
    registry.update("TKT-001", "completed")
    items = registry.query(building="kitchen", status="active")
    summary = registry.summary()

    # CLI
    python registry.py register --building kitchen --type ticket --id TKT-001 --status active
    python registry.py update --id TKT-001 --status completed
    python registry.py query --building kitchen
    python registry.py query --status active
    python registry.py summary
    python registry.py get --id TKT-001
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class WorkItem:
    """A work item registered in the city-wide registry."""

    id: str
    building: str
    type: str  # "ticket", "case", "handoff", "decision", etc.
    status: str  # "pending", "active", "blocked", "completed", "failed"
    priority: str  # "urgent", "high", "normal", "low"
    description: str
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "building": self.building,
            "type": self.type,
            "status": self.status,
            "priority": self.priority,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorkItem":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            building=data["building"],
            type=data["type"],
            status=data["status"],
            priority=data.get("priority", "normal"),
            description=data.get("description", ""),
            created_at=datetime.fromisoformat(data["created_at"])
            if data.get("created_at")
            else datetime.now(),
            updated_at=datetime.fromisoformat(data["updated_at"])
            if data.get("updated_at")
            else None,
            metadata=data.get("metadata", {}),
        )


# Reserved metadata keys in the registry file (not work items)
REGISTRY_METADATA_KEYS = {
    "version",
    "description",
    "items",
    "last_id",
    "created_at",
    "updated_at",
}


class CityRegistry:
    """
    Central registry for all work items across Paradise City.

    Provides a unified view of work happening in all buildings,
    enabling city-wide visibility and coordination.
    """

    DEFAULT_REGISTRY_PATH = (
        Path.home() / ".autonomous" / "paradise-city" / "controltower" / "registry.json"
    )

    def __init__(self, registry_path: Optional[Path] = None):
        """
        Initialize the city registry.

        Args:
            registry_path: Path to the registry JSON file. Defaults to
                          ~/.autonomous/paradise-city/controltower/registry.json
        """
        self.registry_path = (
            Path(registry_path) if registry_path else self.DEFAULT_REGISTRY_PATH
        )
        self._ensure_registry()

    def _ensure_registry(self) -> None:
        """Ensure the registry file exists."""
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.registry_path.exists():
            self._save_registry({})

    def _load_registry(self) -> dict[str, dict]:
        """Load the registry from disk."""
        if not self.registry_path.exists():
            return {}
        return json.loads(self.registry_path.read_text())

    def _get_work_items(self, registry: dict) -> dict[str, dict]:
        """Extract only work items from the registry (exclude metadata keys)."""
        return {
            k: v
            for k, v in registry.items()
            if k not in REGISTRY_METADATA_KEYS
            and isinstance(v, dict)
            and "building" in v
        }

    def _save_registry(self, registry: dict[str, dict]) -> None:
        """Save the registry to disk atomically."""
        tmp_path = self.registry_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(registry, indent=2))
        tmp_path.rename(self.registry_path)

    def register(self, work_item: WorkItem) -> None:
        """
        Register a work item in the city-wide registry.

        If an item with the same ID already exists, it will be updated.

        Args:
            work_item: The work item to register
        """
        registry = self._load_registry()
        registry[work_item.id] = work_item.to_dict()
        self._save_registry(registry)

    def update(self, item_id: str, status: str) -> Optional[WorkItem]:
        """
        Update a work item's status.

        Args:
            item_id: ID of the work item
            status: New status

        Returns:
            Updated WorkItem or None if not found
        """
        registry = self._load_registry()
        if item_id not in registry:
            return None

        registry[item_id]["status"] = status
        registry[item_id]["updated_at"] = datetime.now().isoformat()
        self._save_registry(registry)

        return WorkItem.from_dict(registry[item_id])

    def get(self, item_id: str) -> Optional[WorkItem]:
        """
        Get a specific work item by ID.

        Args:
            item_id: ID of the work item

        Returns:
            WorkItem or None if not found
        """
        registry = self._load_registry()
        if item_id not in registry:
            return None
        return WorkItem.from_dict(registry[item_id])

    def remove(self, item_id: str) -> bool:
        """
        Remove a work item from the registry.

        Args:
            item_id: ID of the work item

        Returns:
            True if removed, False if not found
        """
        registry = self._load_registry()
        if item_id not in registry:
            return False

        del registry[item_id]
        self._save_registry(registry)
        return True

    def query(
        self,
        building: Optional[str] = None,
        status: Optional[str] = None,
        type_: Optional[str] = None,
        priority: Optional[str] = None,
    ) -> list[WorkItem]:
        """
        Query registered work items.

        All filters are optional. Items matching ALL provided filters are returned.

        Args:
            building: Filter by building name
            status: Filter by status
            type_: Filter by work item type
            priority: Filter by priority

        Returns:
            List of matching WorkItem objects
        """
        registry = self._load_registry()
        work_items = self._get_work_items(registry)
        results = []

        for data in work_items.values():
            # Apply filters
            if building and data["building"].lower() != building.lower():
                continue
            if status and data["status"].lower() != status.lower():
                continue
            if type_ and data["type"].lower() != type_.lower():
                continue
            if priority and data.get("priority", "normal").lower() != priority.lower():
                continue

            results.append(WorkItem.from_dict(data))

        # Sort by priority then created_at
        priority_order = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
        results.sort(key=lambda x: (priority_order.get(x.priority, 2), x.created_at))

        return results

    def summary(self) -> dict:
        """
        Get a city-wide work summary.

        Returns:
            Dictionary with:
            - total: Total work items
            - by_building: Count per building
            - by_status: Count per status
            - by_type: Count per type
            - by_priority: Count per priority
            - active: Items with status "active"
            - blocked: Items with status "blocked"
        """
        registry = self._load_registry()
        work_items = self._get_work_items(registry)

        summary = {
            "total": len(work_items),
            "by_building": {},
            "by_status": {},
            "by_type": {},
            "by_priority": {},
            "active": 0,
            "blocked": 0,
            "pending": 0,
        }

        for data in work_items.values():
            # By building
            building = data["building"]
            summary["by_building"][building] = (
                summary["by_building"].get(building, 0) + 1
            )

            # By status
            status = data["status"]
            summary["by_status"][status] = summary["by_status"].get(status, 0) + 1

            # By type
            type_ = data["type"]
            summary["by_type"][type_] = summary["by_type"].get(type_, 0) + 1

            # By priority
            priority = data.get("priority", "normal")
            summary["by_priority"][priority] = (
                summary["by_priority"].get(priority, 0) + 1
            )

            # Special counters
            if status == "active":
                summary["active"] += 1
            elif status == "blocked":
                summary["blocked"] += 1
            elif status == "pending":
                summary["pending"] += 1

        return summary

    def buildings(self) -> list[str]:
        """Get list of all buildings with registered work."""
        registry = self._load_registry()
        work_items = self._get_work_items(registry)
        return sorted(set(data["building"] for data in work_items.values()))


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="City Registry - City-Wide Work Registration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s register --building kitchen --type ticket --id TKT-001 --status active --priority high --desc "Fix auth bug"
  %(prog)s update --id TKT-001 --status completed
  %(prog)s query --building kitchen
  %(prog)s query --status active
  %(prog)s query --building repairshop --status active
  %(prog)s summary
  %(prog)s get --id TKT-001
  %(prog)s remove --id TKT-001
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # register command
    register_parser = subparsers.add_parser("register", help="Register a work item")
    register_parser.add_argument("--id", "-i", required=True, help="Work item ID")
    register_parser.add_argument(
        "--building", "-b", required=True, help="Building name"
    )
    register_parser.add_argument(
        "--type",
        "-t",
        required=True,
        help="Work item type (ticket, case, handoff, etc.)",
    )
    register_parser.add_argument("--status", "-s", required=True, help="Status")
    register_parser.add_argument(
        "--priority",
        "-p",
        default="normal",
        choices=["urgent", "high", "normal", "low"],
        help="Priority level",
    )
    register_parser.add_argument("--desc", "-d", default="", help="Description")
    register_parser.add_argument("--metadata", "-m", default="{}", help="JSON metadata")

    # update command
    update_parser = subparsers.add_parser("update", help="Update work item status")
    update_parser.add_argument("--id", "-i", required=True, help="Work item ID")
    update_parser.add_argument("--status", "-s", required=True, help="New status")

    # query command
    query_parser = subparsers.add_parser("query", help="Query work items")
    query_parser.add_argument("--building", "-b", help="Filter by building")
    query_parser.add_argument("--status", "-s", help="Filter by status")
    query_parser.add_argument("--type", "-t", help="Filter by type")
    query_parser.add_argument("--priority", "-p", help="Filter by priority")

    # summary command
    subparsers.add_parser("summary", help="Show city-wide summary")

    # get command
    get_parser = subparsers.add_parser("get", help="Get a specific work item")
    get_parser.add_argument("--id", "-i", required=True, help="Work item ID")

    # remove command
    remove_parser = subparsers.add_parser("remove", help="Remove a work item")
    remove_parser.add_argument("--id", "-i", required=True, help="Work item ID")

    # buildings command
    subparsers.add_parser("buildings", help="List buildings with registered work")

    args = parser.parse_args()
    registry = CityRegistry()

    if args.command == "register":
        try:
            metadata = json.loads(args.metadata)
            work_item = WorkItem(
                id=args.id,
                building=args.building,
                type=args.type,
                status=args.status,
                priority=args.priority,
                description=args.desc,
                metadata=metadata,
            )
            registry.register(work_item)
            print(f"Registered: {args.id}")
            print(f"  Building: {args.building}")
            print(f"  Type: {args.type}")
            print(f"  Status: {args.status}")
            print(f"  Priority: {args.priority}")
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON metadata - {e}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "update":
        item = registry.update(args.id, args.status)
        if item:
            print(f"Updated: {args.id}")
            print(f"  Status: {item.status}")
            print(
                f"  Updated at: {item.updated_at.isoformat() if item.updated_at else 'N/A'}"
            )
        else:
            print(f"Work item not found: {args.id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "query":
        items = registry.query(
            building=args.building,
            status=args.status,
            type_=args.type,
            priority=args.priority,
        )
        if items:
            # Build filter description
            filters = []
            if args.building:
                filters.append(f"building={args.building}")
            if args.status:
                filters.append(f"status={args.status}")
            if args.type:
                filters.append(f"type={args.type}")
            if args.priority:
                filters.append(f"priority={args.priority}")
            filter_desc = ", ".join(filters) if filters else "all"

            print(f"Work items ({filter_desc}): {len(items)}\n")
            for item in items:
                priority_marker = {
                    "urgent": "!",
                    "high": "*",
                    "normal": "-",
                    "low": ".",
                }
                marker = priority_marker.get(item.priority, "-")
                print(f"[{marker}] {item.id} ({item.building}/{item.type})")
                print(f"    Status: {item.status}")
                if item.description:
                    desc = (
                        item.description[:60] + "..."
                        if len(item.description) > 60
                        else item.description
                    )
                    print(f"    Desc: {desc}")
                print()
        else:
            print("No matching work items")

    elif args.command == "summary":
        summary = registry.summary()
        print("City-Wide Work Summary")
        print("=" * 40)
        print(f"Total Items: {summary['total']}")
        print(f"  Active: {summary['active']}")
        print(f"  Blocked: {summary['blocked']}")
        print(f"  Pending: {summary['pending']}")
        print()

        if summary["by_building"]:
            print("By Building:")
            for building, count in sorted(summary["by_building"].items()):
                print(f"  {building}: {count}")
            print()

        if summary["by_status"]:
            print("By Status:")
            for status, count in sorted(summary["by_status"].items()):
                print(f"  {status}: {count}")
            print()

        if summary["by_type"]:
            print("By Type:")
            for type_, count in sorted(summary["by_type"].items()):
                print(f"  {type_}: {count}")
            print()

        if summary["by_priority"]:
            print("By Priority:")
            priority_order = ["urgent", "high", "normal", "low"]
            for priority in priority_order:
                if priority in summary["by_priority"]:
                    print(f"  {priority}: {summary['by_priority'][priority]}")

    elif args.command == "get":
        item = registry.get(args.id)
        if item:
            print(json.dumps(item.to_dict(), indent=2))
        else:
            print(f"Work item not found: {args.id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "remove":
        if registry.remove(args.id):
            print(f"Removed: {args.id}")
        else:
            print(f"Work item not found: {args.id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "buildings":
        buildings = registry.buildings()
        if buildings:
            print("Buildings with registered work:")
            for building in buildings:
                print(f"  {building}")
        else:
            print("No buildings with registered work")


if __name__ == "__main__":
    main()
