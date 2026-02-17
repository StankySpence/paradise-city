#!/usr/bin/env python3
"""
Paradise City Dispatch Board

City-wide visibility into all active work across all buildings.

Usage:
    python dispatch.py status                    # Full status
    python dispatch.py status --building factory # Specific building
    python dispatch.py status --json             # JSON output
    python dispatch.py status --verbose          # Detailed work item info
    python dispatch.py summary                   # Counts only
    python dispatch.py active                    # Active items
    python dispatch.py active --verbose          # Active items with details
    python dispatch.py blocked                   # Blocked items
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# Paths
PARADISE_RUNTIME = Path.home() / ".autonomous" / "paradise-city"
FACTORY_RUNTIME = Path.home() / ".autonomous" / "factory"
HANDOFFS_DIR = Path.home() / ".autonomous" / "thoughts" / "handoffs"
OUTPUT_FILE = PARADISE_RUNTIME / "infrastructure" / "dispatch_status.json"


@dataclass
class WorkItem:
    """Represents a single work item in the city."""

    id: str
    building: str
    type: str  # ticket, handoff, experiment, test, etc.
    status: str  # pending, active, blocked, in_transit, queued, running, etc.
    priority: str  # P0, P1, P2, P3
    description: str
    created_at: datetime
    updated_at: datetime
    # Extended fields for verbose output
    source_file: Optional[str] = None
    context: Optional[dict] = None
    assigned_to: Optional[str] = None
    tags: Optional[list[str]] = None

    def to_dict(self) -> dict:
        """Convert to dict with ISO timestamps."""
        d = asdict(self)
        d["created_at"] = self.created_at.isoformat() if self.created_at else None
        d["updated_at"] = self.updated_at.isoformat() if self.updated_at else None
        return d

    def verbose_str(self) -> str:
        """Generate verbose string representation with all details."""
        lines = [
            f"  {'=' * 56}",
            f"  ID:          {self.id}",
            f"  Building:    {self.building}",
            f"  Type:        {self.type}",
            f"  Status:      {self.status}",
            f"  Priority:    {self.priority}",
            f"  Description: {self.description}",
        ]
        if self.created_at:
            lines.append(f"  Created:     {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        if self.updated_at:
            lines.append(f"  Updated:     {self.updated_at.strftime('%Y-%m-%d %H:%M:%S')}")
        if self.source_file:
            lines.append(f"  Source:      {self.source_file}")
        if self.assigned_to:
            lines.append(f"  Assigned:    {self.assigned_to}")
        if self.tags:
            lines.append(f"  Tags:        {', '.join(self.tags)}")
        if self.context:
            lines.append(f"  Context:     {json.dumps(self.context, default=str)[:60]}...")
        return "\n".join(lines)


class DispatchBoard:
    """City-wide dispatch board showing all active work."""

    def __init__(self):
        # v3 Annexes architecture
        self.buildings = [
            # Command Annex
            "controltower",
            # Port Annex
            "port",
            "customs",
            "immigration",
            "embassy",
            # Factory Annex
            "factory",
            "rnd",
            # QA Annex
            "testtrack",
            "repairshop",
            # Commons Annex
            "memory",
            "museum",
            "postal",
            "infrastructure",
            "streetsweeper",
        ]

    def status(self, building: Optional[str] = None) -> dict:
        """
        Get status of all work items, optionally filtered by building.

        Args:
            building: Optional building name to filter by

        Returns:
            Dict with timestamp, summary, active_items, blocked_items
        """
        all_items = self.active()

        if building:
            all_items = [i for i in all_items if i.building == building]

        # Calculate summary
        summary = {}
        for b in self.buildings:
            building_items = [i for i in all_items if i.building == b]
            summary[b] = self._calculate_building_summary(b, building_items)

        active_items = [
            i.to_dict() for i in all_items if i.status not in ("blocked", "delivered", "completed")
        ]
        blocked_items = [i.to_dict() for i in all_items if i.status == "blocked"]

        return {
            "timestamp": datetime.now().isoformat() + "Z",
            "summary": summary,
            "active_items": active_items,
            "blocked_items": blocked_items,
        }

    def _calculate_building_summary(self, building: str, items: list[WorkItem]) -> dict:
        """Calculate summary for a specific building."""
        if building == "factory":
            return {
                "active": len([i for i in items if i.status == "active"]),
                "pending": len([i for i in items if i.status == "pending"]),
                "blocked": len([i for i in items if i.status == "blocked"]),
            }
        elif building == "postal":
            return {
                "in_transit": len([i for i in items if i.status in ("in_transit", "pending")]),
                "delivered": len([i for i in items if i.status == "delivered"]),
            }
        elif building == "testtrack":
            return {
                "queued": len([i for i in items if i.status in ("pending", "queued")]),
                "running": len([i for i in items if i.status in ("active", "running")]),
            }
        elif building == "rnd":
            return {
                "experiments": len([i for i in items if i.type == "experiment"]),
                "research": len([i for i in items if i.type == "research"]),
                "active": len([i for i in items if i.status == "active"]),
            }
        else:
            # Generic summary
            return {
                "total": len(items),
                "active": len([i for i in items if i.status == "active"]),
            }

    def _scan_factory(self) -> list[WorkItem]:
        """Scan factory for tickets."""
        items = []
        seen_ids = set()

        # Check both runtime locations (dedupe by ID)
        for runtime in [FACTORY_RUNTIME, PARADISE_RUNTIME / "factory"]:
            tickets_dir = runtime / "tickets"
            if not tickets_dir.exists():
                continue

            for status_dir in ["pending", "active", "blocked"]:
                status_path = tickets_dir / status_dir
                if not status_path.exists():
                    continue

                for f in status_path.glob("*.json"):
                    try:
                        data = json.loads(f.read_text())
                        item_id = (data.get("id") or f.stem)[:12]

                        # Skip duplicates
                        if item_id in seen_ids:
                            continue
                        seen_ids.add(item_id)

                        item = WorkItem(
                            id=item_id,
                            building="factory",
                            type="ticket",
                            status=status_dir,
                            priority=data.get("priority", "P2"),
                            description=data.get("description", data.get("task", ""))[:50],
                            created_at=self._parse_datetime(data.get("created_at")),
                            updated_at=self._parse_datetime(
                                data.get("updated_at", data.get("started_at"))
                            ),
                            source_file=str(f),
                            context=data.get("context"),
                            assigned_to=data.get("assigned_to", data.get("station")),
                            tags=data.get("tags", []),
                        )
                        items.append(item)
                    except (json.JSONDecodeError, OSError):
                        pass

        return items

    def _scan_postal(self) -> list[WorkItem]:
        """Scan postal for handoffs."""
        items = []

        # Check postal inbox/outbox
        postal_dir = PARADISE_RUNTIME / "postal"

        # Scan inbox (pending delivery)
        inbox = postal_dir / "inbox"
        if inbox.exists():
            for f in inbox.glob("*.md"):
                items.append(self._parse_handoff_file(f, "in_transit"))

        # Scan outbox (in transit)
        outbox = postal_dir / "outbox"
        if outbox.exists():
            for f in outbox.glob("*.md"):
                items.append(self._parse_handoff_file(f, "in_transit"))

        # Check global handoffs directory
        if HANDOFFS_DIR.exists():
            for f in HANDOFFS_DIR.glob("*.md"):
                items.append(self._parse_handoff_file(f, "pending"))

        return items

    def _parse_handoff_file(self, f: Path, default_status: str) -> WorkItem:
        """Parse a handoff markdown file."""
        try:
            content = f.read_text()
            # Extract title from first line
            title = content.split("\n")[0].replace("#", "").strip()[:50]
            priority = "P1" if "High" in content[:200] else "P2"
        except OSError:
            title = f.stem
            priority = "P2"

        stat = f.stat()
        return WorkItem(
            id=f"HO-{f.stem[:8]}",
            building="postal",
            type="handoff",
            status=default_status,
            priority=priority,
            description=title,
            created_at=datetime.fromtimestamp(stat.st_ctime),
            updated_at=datetime.fromtimestamp(stat.st_mtime),
        )

    def _scan_testtrack(self) -> list[WorkItem]:
        """Scan testtrack for test jobs."""
        items = []

        testtrack_dir = PARADISE_RUNTIME / "testtrack"
        if not testtrack_dir.exists():
            return items

        # Check queue
        queue_dir = testtrack_dir / "queue"
        if queue_dir.exists():
            for f in queue_dir.glob("*.json"):
                items.append(self._parse_test_file(f, "queued"))

        # Check running
        running_dir = testtrack_dir / "running"
        if running_dir.exists():
            for f in running_dir.glob("*.json"):
                items.append(self._parse_test_file(f, "running"))

        return items

    def _parse_test_file(self, f: Path, status: str) -> WorkItem:
        """Parse a test job file."""
        try:
            data = json.loads(f.read_text())
            stat = f.stat()
            return WorkItem(
                id=data.get("id", f.stem)[:12],
                building="testtrack",
                type="test",
                status=status,
                priority=data.get("priority", "P2"),
                description=data.get("description", data.get("name", ""))[:50],
                created_at=self._parse_datetime(data.get("created_at"))
                or datetime.fromtimestamp(stat.st_ctime),
                updated_at=self._parse_datetime(data.get("updated_at"))
                or datetime.fromtimestamp(stat.st_mtime),
            )
        except (json.JSONDecodeError, OSError):
            stat = f.stat()
            return WorkItem(
                id=f.stem[:12],
                building="testtrack",
                type="test",
                status=status,
                priority="P2",
                description=f.stem,
                created_at=datetime.fromtimestamp(stat.st_ctime),
                updated_at=datetime.fromtimestamp(stat.st_mtime),
            )

    def _scan_rnd(self) -> list[WorkItem]:
        """Scan R&D for experiments and research."""
        items = []

        rnd_dir = PARADISE_RUNTIME / "rnd"
        if not rnd_dir.exists():
            return items

        # Check experiments directory
        experiments_dir = rnd_dir / "experiments"
        if experiments_dir.exists():
            for f in experiments_dir.glob("*.json"):
                try:
                    data = json.loads(f.read_text())
                    status = data.get("status", "active")
                    stat = f.stat()
                    items.append(
                        WorkItem(
                            id=data.get("id", f.stem)[:12],
                            building="rnd",
                            type="experiment",
                            status=status,
                            priority=data.get("priority", "P3"),
                            description=data.get("description", data.get("name", ""))[:50],
                            created_at=self._parse_datetime(data.get("created_at"))
                            or datetime.fromtimestamp(stat.st_ctime),
                            updated_at=self._parse_datetime(data.get("updated_at"))
                            or datetime.fromtimestamp(stat.st_mtime),
                        )
                    )
                except (json.JSONDecodeError, OSError):
                    pass

        # Check research directory
        research_dir = rnd_dir / "research"
        if research_dir.exists():
            for f in research_dir.glob("*.json"):
                try:
                    data = json.loads(f.read_text())
                    status = data.get("status", "active")
                    stat = f.stat()
                    items.append(
                        WorkItem(
                            id=data.get("id", f.stem)[:12],
                            building="rnd",
                            type="research",
                            status=status,
                            priority=data.get("priority", "P3"),
                            description=data.get("question", data.get("name", ""))[:50],
                            created_at=self._parse_datetime(data.get("created_at"))
                            or datetime.fromtimestamp(stat.st_ctime),
                            updated_at=self._parse_datetime(data.get("updated_at"))
                            or datetime.fromtimestamp(stat.st_mtime),
                        )
                    )
                except (json.JSONDecodeError, OSError):
                    pass

        return items

    def _scan_building(self, building: str) -> list[WorkItem]:
        """Generic building scanner."""
        if building == "factory":
            return self._scan_factory()
        elif building == "postal":
            return self._scan_postal()
        elif building == "testtrack":
            return self._scan_testtrack()
        elif building == "rnd":
            return self._scan_rnd()
        else:
            # Generic scan for other buildings
            items = []
            building_dir = PARADISE_RUNTIME / building

            if building_dir.exists():
                # Scan for any JSON files in work/active directories
                for subdir in ["work", "active", "queue", "pending"]:
                    work_dir = building_dir / subdir
                    if work_dir.exists():
                        for f in work_dir.glob("*.json"):
                            try:
                                data = json.loads(f.read_text())
                                stat = f.stat()
                                items.append(
                                    WorkItem(
                                        id=data.get("id", f.stem)[:12],
                                        building=building,
                                        type=data.get("type", "work"),
                                        status=data.get("status", "active"),
                                        priority=data.get("priority", "P2"),
                                        description=data.get("description", "")[:50],
                                        created_at=self._parse_datetime(data.get("created_at"))
                                        or datetime.fromtimestamp(stat.st_ctime),
                                        updated_at=self._parse_datetime(data.get("updated_at"))
                                        or datetime.fromtimestamp(stat.st_mtime),
                                    )
                                )
                            except (json.JSONDecodeError, OSError):
                                pass

            return items

    def _parse_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        """Parse datetime string to datetime object."""
        if not dt_str:
            return None
        try:
            # Handle ISO format with or without Z
            dt_str = dt_str.replace("Z", "+00:00")
            return datetime.fromisoformat(dt_str)
        except (ValueError, AttributeError):
            return None

    def summary(self) -> dict:
        """Get summary counts per building."""
        full_status = self.status()
        return {
            "timestamp": full_status["timestamp"],
            "summary": full_status["summary"],
            "total_active": len(full_status["active_items"]),
            "total_blocked": len(full_status["blocked_items"]),
        }

    def active(self) -> list[WorkItem]:
        """Get all active work items across city."""
        items = []
        for building in self.buildings:
            items.extend(self._scan_building(building))
        return items

    def blocked(self) -> list[WorkItem]:
        """Get all blocked work items."""
        return [i for i in self.active() if i.status == "blocked"]

    def get_board_state(self) -> dict:
        """
        Get current state of the dispatch board.

        Returns:
            Dict containing:
            - active_agents: Dict[building -> count] of active agents by building
            - pending_tickets: Dict[priority -> list[WorkItem]] of unassigned pending tickets
            - recent_completions: List[WorkItem] of completed work in last hour
        """
        all_items = self.active()

        # Count active agents by building
        active_agents = {}
        for building in self.buildings:
            building_active = [
                i for i in all_items if i.building == building and i.status == "active"
            ]
            if building_active:
                active_agents[building] = len(building_active)

        # Group pending tickets by priority (unassigned only)
        pending_tickets = {"P0": [], "P1": [], "P2": [], "P3": []}
        for item in all_items:
            if item.status == "pending" and not item.assigned_to:
                if item.priority in pending_tickets:
                    pending_tickets[item.priority].append(item)

        # Find recent completions (last hour)
        recent_completions = []
        one_hour_ago = datetime.now() - timedelta(hours=1)

        # Scan completed directories
        for runtime in [FACTORY_RUNTIME, PARADISE_RUNTIME / "factory"]:
            completed_dir = runtime / "tickets" / "completed"
            if completed_dir.exists():
                for f in completed_dir.glob("*.json"):
                    try:
                        data = json.loads(f.read_text())
                        completed_at = self._parse_datetime(data.get("completed_at"))
                        if completed_at and completed_at > one_hour_ago:
                            item = WorkItem(
                                id=(data.get("id") or f.stem)[:12],
                                building="factory",
                                type="ticket",
                                status="completed",
                                priority=data.get("priority", "P2"),
                                description=data.get("description", data.get("task", ""))[:50],
                                created_at=self._parse_datetime(data.get("created_at")),
                                updated_at=completed_at,
                                assigned_to=data.get("assigned_to", data.get("station")),
                            )
                            recent_completions.append(item)
                    except (json.JSONDecodeError, OSError):
                        pass

        return {
            "active_agents": active_agents,
            "pending_tickets": {
                k: [item.to_dict() for item in v] for k, v in pending_tickets.items()
            },
            "recent_completions": [item.to_dict() for item in recent_completions],
        }

    def assign_next(self, building: str) -> Optional[dict]:
        """
        Pull highest-priority unassigned ticket for a building.

        Args:
            building: Building name to assign work to

        Returns:
            Dict with ticket info if found, None if no pending tickets available
        """
        all_items = self.active()

        # Get pending tickets for this building (unassigned only)
        pending = [
            i
            for i in all_items
            if i.building == building and i.status == "pending" and not i.assigned_to
        ]

        if not pending:
            return None

        # Sort by priority (P0 > P1 > P2 > P3), then by created_at (oldest first)
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        pending.sort(
            key=lambda x: (priority_order.get(x.priority, 9), x.created_at or datetime.max)
        )

        # Return highest priority ticket
        next_ticket = pending[0]
        return next_ticket.to_dict()

    def get_bottlenecks(self) -> list:
        """
        Identify buildings with queue depth > 3.

        Returns:
            List of dicts with building name and queue depth for bottlenecked buildings
        """
        all_items = self.active()
        bottlenecks = []

        for building in self.buildings:
            # Count pending items for this building
            pending_count = len(
                [i for i in all_items if i.building == building and i.status == "pending"]
            )

            if pending_count > 3:
                bottlenecks.append({"building": building, "queue_depth": pending_count})

        # Sort by queue depth (highest first)
        bottlenecks.sort(key=lambda x: x["queue_depth"], reverse=True)

        return bottlenecks

    def write_status(self) -> Path:
        """Write status to output file for dashboard consumption."""
        status = self.status()

        # Ensure output directory exists
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

        # Atomic write
        tmp_file = OUTPUT_FILE.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(status, indent=2, default=str))
        tmp_file.rename(OUTPUT_FILE)

        return OUTPUT_FILE


def print_status(board: DispatchBoard, building: Optional[str] = None, verbose: bool = False):
    """Print status in human-readable format."""
    status = board.status(building)

    print("\n" + "=" * 60)
    print(" PARADISE CITY DISPATCH BOARD")
    print(f" {status['timestamp']}")
    print("=" * 60)

    # Summary by building
    print("\n BUILDING SUMMARY")
    print("-" * 40)
    for bldg, counts in status["summary"].items():
        if any(v > 0 for v in counts.values()):
            counts_str = " | ".join(f"{k}: {v}" for k, v in counts.items())
            print(f"  {bldg:<12} {counts_str}")

    # Active items
    if status["active_items"]:
        print(f"\n ACTIVE ITEMS ({len(status['active_items'])})")
        print("-" * 40)
        if verbose:
            # Verbose mode: show full details for each item
            for item in status["active_items"]:
                work_item = WorkItem(
                    id=item["id"],
                    building=item["building"],
                    type=item["type"],
                    status=item["status"],
                    priority=item["priority"],
                    description=item["description"],
                    created_at=datetime.fromisoformat(item["created_at"])
                    if item.get("created_at")
                    else None,
                    updated_at=datetime.fromisoformat(item["updated_at"])
                    if item.get("updated_at")
                    else None,
                    source_file=item.get("source_file"),
                    context=item.get("context"),
                    assigned_to=item.get("assigned_to"),
                    tags=item.get("tags"),
                )
                print(work_item.verbose_str())
        else:
            for item in status["active_items"][:10]:
                print(f"  [{item['building']:<10}] {item['id']}: {item['description'][:40]}")
            if len(status["active_items"]) > 10:
                print(f"  ... and {len(status['active_items']) - 10} more")

    # Blocked items
    if status["blocked_items"]:
        print(f"\n BLOCKED ITEMS ({len(status['blocked_items'])})")
        print("-" * 40)
        if verbose:
            for item in status["blocked_items"]:
                work_item = WorkItem(
                    id=item["id"],
                    building=item["building"],
                    type=item["type"],
                    status=item["status"],
                    priority=item["priority"],
                    description=item["description"],
                    created_at=datetime.fromisoformat(item["created_at"])
                    if item.get("created_at")
                    else None,
                    updated_at=datetime.fromisoformat(item["updated_at"])
                    if item.get("updated_at")
                    else None,
                    source_file=item.get("source_file"),
                    context=item.get("context"),
                    assigned_to=item.get("assigned_to"),
                    tags=item.get("tags"),
                )
                print(work_item.verbose_str())
        else:
            for item in status["blocked_items"]:
                print(f"  [{item['building']:<10}] {item['id']}: {item['description'][:40]}")

    if not status["active_items"] and not status["blocked_items"]:
        print("\n  City is quiet - no active work items")

    print("\n" + "=" * 60)


def print_summary(board: DispatchBoard):
    """Print summary counts only."""
    summary = board.summary()

    print("\n PARADISE CITY - SUMMARY")
    print("=" * 40)
    print(f" Total Active:  {summary['total_active']}")
    print(f" Total Blocked: {summary['total_blocked']}")
    print("-" * 40)

    for bldg, counts in summary["summary"].items():
        if any(v > 0 for v in counts.values()):
            total = sum(counts.values())
            print(f"  {bldg:<12} {total}")

    print("=" * 40)


def print_active(board: DispatchBoard, verbose: bool = False):
    """Print active items list."""
    items = board.active()

    print("\n ACTIVE WORK ITEMS")
    print("=" * 60)

    if not items:
        print("  No active work items")
    else:
        if verbose:
            for item in items:
                print(item.verbose_str())
        else:
            for item in items:
                status_icon = "o" if item.status == "active" else "-"
                print(
                    f"  [{status_icon}] {item.building:<10} | {item.id:<12} | {item.description[:35]}"
                )

    print("=" * 60)
    print(f" Total: {len(items)}")


def print_blocked(board: DispatchBoard, verbose: bool = False):
    """Print blocked items list."""
    items = board.blocked()

    print("\n BLOCKED WORK ITEMS")
    print("=" * 60)

    if not items:
        print("  No blocked items - all clear!")
    else:
        if verbose:
            for item in items:
                print(item.verbose_str())
        else:
            for item in items:
                print(f"  [X] {item.building:<10} | {item.id:<12} | {item.description[:35]}")

    print("=" * 60)
    print(f" Total Blocked: {len(items)}")


def main():
    parser = argparse.ArgumentParser(description="Paradise City Dispatch Board")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Status command
    status_parser = subparsers.add_parser("status", help="Get full status")
    status_parser.add_argument("--building", "-b", help="Filter by building")
    status_parser.add_argument("--json", "-j", action="store_true", help="JSON output")
    status_parser.add_argument(
        "--verbose", "-v", action="store_true", help="Show detailed work item info"
    )
    status_parser.add_argument("--write", "-w", action="store_true", help="Write to status file")

    # Summary command
    summary_parser = subparsers.add_parser("summary", help="Get summary counts")
    summary_parser.add_argument("--json", "-j", action="store_true", help="JSON output")

    # Active command
    active_parser = subparsers.add_parser("active", help="List active items")
    active_parser.add_argument("--json", "-j", action="store_true", help="JSON output")
    active_parser.add_argument(
        "--verbose", "-v", action="store_true", help="Show detailed work item info"
    )

    # Blocked command
    blocked_parser = subparsers.add_parser("blocked", help="List blocked items")
    blocked_parser.add_argument("--json", "-j", action="store_true", help="JSON output")
    blocked_parser.add_argument(
        "--verbose", "-v", action="store_true", help="Show detailed work item info"
    )

    args = parser.parse_args()

    board = DispatchBoard()

    if args.command == "status" or args.command is None:
        building = getattr(args, "building", None)
        use_json = getattr(args, "json", False)
        verbose = getattr(args, "verbose", False)
        write_file = getattr(args, "write", False)

        if write_file:
            path = board.write_status()
            print(f"Status written to: {path}")
        elif use_json:
            print(json.dumps(board.status(building), indent=2, default=str))
        else:
            print_status(board, building, verbose)

    elif args.command == "summary":
        if args.json:
            print(json.dumps(board.summary(), indent=2, default=str))
        else:
            print_summary(board)

    elif args.command == "active":
        verbose = getattr(args, "verbose", False)
        if args.json:
            items = [i.to_dict() for i in board.active()]
            print(json.dumps(items, indent=2, default=str))
        else:
            print_active(board, verbose)

    elif args.command == "blocked":
        verbose = getattr(args, "verbose", False)
        if args.json:
            items = [i.to_dict() for i in board.blocked()]
            print(json.dumps(items, indent=2, default=str))
        else:
            print_blocked(board, verbose)


if __name__ == "__main__":
    main()
