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
        building="factory",
        type="ticket",
        status="active",
        priority="high",
        description="Fix auth bug"
    ))
    registry.update("TKT-001", "completed")
    items = registry.query(building="factory", status="active")
    summary = registry.summary()

    # CLI
    python registry.py register --building factory --type ticket --id TKT-001 --status active
    python registry.py update --id TKT-001 --status completed
    python registry.py query --building factory
    python registry.py query --status active
    python registry.py summary
    python registry.py get --id TKT-001
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

# Auto-cleanup configuration (hours after which orphans are automatically cleared)
# Set to 0 to disable auto-cleanup
REGISTRY_AUTO_CLEANUP_HOURS = float(os.environ.get("REGISTRY_AUTO_CLEANUP_HOURS", "4"))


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
  %(prog)s register --building factory --type ticket --id TKT-001 --status active --priority high --desc "Fix auth bug"
  %(prog)s update --id TKT-001 --status completed
  %(prog)s query --building factory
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


# =============================================================================
# WorkRegistry - Active Work Tracking with Conflict Detection
# =============================================================================
# This extends CityRegistry with real-time conflict detection for v3 architecture


@dataclass
class ActiveWork:
    """An active work item being tracked for conflicts."""
    work_id: str
    building: str
    topics: list[str]
    started_at: datetime = field(default_factory=datetime.now)
    estimated_cost: float = 0.0
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "work_id": self.work_id,
            "building": self.building,
            "topics": self.topics,
            "started_at": self.started_at.isoformat(),
            "estimated_cost": self.estimated_cost,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ActiveWork":
        return cls(
            work_id=data["work_id"],
            building=data["building"],
            topics=data.get("topics", []),
            started_at=datetime.fromisoformat(data["started_at"]) if data.get("started_at") else datetime.now(),
            estimated_cost=data.get("estimated_cost", 0.0),
            description=data.get("description", ""),
        )


class WorkRegistry:
    """
    Work Registry - Active Work Tracking with Conflict Detection.

    Tracks currently active work across buildings to:
    - Prevent parallel work on same topics (wasted budget)
    - Detect orphaned work (started but never completed)
    - Provide visibility into what's happening city-wide

    Usage:
        registry = WorkRegistry()

        # Before starting work, check for conflicts
        conflicts = registry.check_conflicts(["auth", "security"])
        if conflicts:
            print(f"BLOCKED: {conflicts[0].building} already working on auth")

        # Register work
        registry.register_work("factory", "TKT-001", ["auth", "login"])

        # When done
        registry.complete_work("TKT-001")
    """

    DEFAULT_PATH = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "active_work.json"

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else self.DEFAULT_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_file()

    def _ensure_file(self) -> None:
        if not self.path.exists():
            self._save([])

    def _load(self) -> list[ActiveWork]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text())
            return [ActiveWork.from_dict(item) for item in data.get("active", [])]
        except (json.JSONDecodeError, KeyError):
            return []

    def _save(self, items: list[ActiveWork]) -> None:
        data = {
            "active": [item.to_dict() for item in items],
            "updated_at": datetime.now().isoformat(),
        }
        tmp_path = self.path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, indent=2))
        tmp_path.rename(self.path)

    def register_work(
        self,
        building: str,
        work_id: str,
        topics: list[str],
        estimated_cost: float = 0.0,
        description: str = "",
    ) -> ActiveWork:
        """
        Register new active work.

        Args:
            building: Building doing the work
            work_id: Unique work ID
            topics: Topic tags for conflict detection
            estimated_cost: Estimated cost in dollars
            description: Optional description

        Returns:
            The registered ActiveWork
        """
        items = self._load()

        # Remove any existing work with same ID
        items = [w for w in items if w.work_id != work_id]

        work = ActiveWork(
            work_id=work_id,
            building=building,
            topics=topics,
            estimated_cost=estimated_cost,
            description=description,
        )
        items.append(work)
        self._save(items)
        return work

    def complete_work(self, work_id: str) -> bool:
        """
        Mark work as complete (remove from active list).

        Args:
            work_id: Work ID to complete

        Returns:
            True if found and removed, False otherwise
        """
        items = self._load()
        original_count = len(items)
        items = [w for w in items if w.work_id != work_id]
        if len(items) < original_count:
            self._save(items)
            return True
        return False

    def check_conflicts(self, topics: list[str]) -> list[ActiveWork]:
        """
        Check if any active work has overlapping topics.

        Args:
            topics: Topics to check for conflicts

        Returns:
            List of conflicting ActiveWork items
        """
        items = self._load()
        topic_set = set(t.lower() for t in topics)
        conflicts = []

        for work in items:
            work_topics = set(t.lower() for t in work.topics)
            if topic_set & work_topics:  # Intersection
                conflicts.append(work)

        return conflicts

    def get_all_active(self) -> list[ActiveWork]:
        """Get all active work items, with auto-cleanup of stale orphans."""
        # Auto-cleanup on access if enabled
        if REGISTRY_AUTO_CLEANUP_HOURS > 0:
            self._auto_cleanup()
        return self._load()

    def _auto_cleanup(self) -> None:
        """Automatically clear orphans older than REGISTRY_AUTO_CLEANUP_HOURS."""
        cleared = self.clear_orphaned(max_age_hours=REGISTRY_AUTO_CLEANUP_HOURS)
        if cleared > 0:
            # Log cleanup (could add Slack notification here too)
            pass

    def get_by_building(self, building: str) -> list[ActiveWork]:
        """Get active work for a specific building."""
        items = self._load()
        return [w for w in items if w.building.lower() == building.lower()]

    def get_orphaned(self, max_age_hours: float = 1.0) -> list[ActiveWork]:
        """
        Find orphaned work (active longer than max_age_hours).

        Args:
            max_age_hours: Maximum age in hours before considered orphaned

        Returns:
            List of orphaned work items
        """
        from datetime import timedelta

        items = self._load()
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        return [w for w in items if w.started_at < cutoff]

    def clear_orphaned(self, max_age_hours: float = 24.0) -> int:
        """
        Clear orphaned work older than max_age_hours.

        Args:
            max_age_hours: Maximum age in hours

        Returns:
            Number of items cleared
        """
        from datetime import timedelta

        items = self._load()
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        original_count = len(items)
        items = [w for w in items if w.started_at >= cutoff]
        self._save(items)
        return original_count - len(items)

    def status(self) -> dict:
        """Get work registry status."""
        items = self._load()
        by_building = {}
        for work in items:
            by_building[work.building] = by_building.get(work.building, 0) + 1

        return {
            "total_active": len(items),
            "by_building": by_building,
            "orphaned_1h": len(self.get_orphaned(1.0)),
            "orphaned_24h": len(self.get_orphaned(24.0)),
        }


# Singleton accessor
_work_registry_instance: Optional[WorkRegistry] = None


def get_registry() -> WorkRegistry:
    """Get or create the singleton WorkRegistry instance."""
    global _work_registry_instance
    if _work_registry_instance is None:
        _work_registry_instance = WorkRegistry()
    return _work_registry_instance


def reset_registry() -> None:
    """Reset the singleton WorkRegistry instance."""
    global _work_registry_instance
    _work_registry_instance = None


if __name__ == "__main__":
    main()
