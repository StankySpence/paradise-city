#!/usr/bin/env python3
"""
Shadow Worker System - Active parallel verification.

Shadow workers catch lazy implementations by:
1. Executing same task with different approach
2. Comparing outputs for divergence
3. Flagging discrepancies for review

Grid Events:
- shadow.assigned - Shadow task started
- shadow.completed - Shadow finished
- shadow.divergence - Outputs differ significantly

Usage:
    from testtrack.shadow import ShadowManager, get_shadow_manager

    manager = get_shadow_manager()
    shadow_id = await manager.assign_shadow(ticket_id, original_output)
    result = await manager.compare(shadow_id)
"""

import argparse
import hashlib
import json
import random
import sys
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from enum import Enum
from pathlib import Path
from typing import Optional

# Data paths
SHADOW_ROOT = Path.home() / ".autonomous" / "paradise-city" / "testtrack" / "shadows"

# Divergence threshold - outputs differ more than this trigger a divergence event
DIVERGENCE_THRESHOLD = 0.3  # 30% difference

# Priority thresholds for shadow assignment
SHADOW_P2_SAMPLE_RATE = 0.2  # 20% of P2 tickets get shadows


class ShadowStatus(Enum):
    """Status of a shadow task."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    DIVERGED = "diverged"
    MATCHED = "matched"


@dataclass
class ShadowTask:
    """A shadow execution of a ticket."""

    shadow_id: str
    ticket_id: str
    original_output: str
    shadow_output: Optional[str] = None
    status: ShadowStatus = ShadowStatus.PENDING
    divergence_score: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None
    comparison_details: Optional[dict] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "shadow_id": self.shadow_id,
            "ticket_id": self.ticket_id,
            "original_output": self.original_output,
            "shadow_output": self.shadow_output,
            "status": self.status.value,
            "divergence_score": self.divergence_score,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "comparison_details": self.comparison_details,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ShadowTask":
        """Create from dictionary."""
        return cls(
            shadow_id=data["shadow_id"],
            ticket_id=data["ticket_id"],
            original_output=data["original_output"],
            shadow_output=data.get("shadow_output"),
            status=ShadowStatus(data["status"]),
            divergence_score=data.get("divergence_score", 0.0),
            created_at=data["created_at"],
            completed_at=data.get("completed_at"),
            comparison_details=data.get("comparison_details"),
        )


# Grid integration (lazy load)
_grid = None


def get_grid():
    """Lazily load Grid for pub/sub (graceful if unavailable)."""
    global _grid
    if _grid is None:
        try:
            from controltower.grid import get_grid as _get_grid

            _grid = _get_grid(persist=True)
        except ImportError:
            _grid = None
    return _grid


def publish_event(topic: str, data: dict, source: str = "testtrack.shadow"):
    """Publish event to Grid (fire-and-forget)."""
    grid = get_grid()
    if grid:
        try:
            grid.publish_sync(topic, data, source)
        except Exception:
            pass  # Graceful degradation


class ShadowManager:
    """Manages shadow worker assignments and comparisons."""

    def __init__(self):
        """Initialize the shadow manager."""
        SHADOW_ROOT.mkdir(parents=True, exist_ok=True)
        self.active_shadows: dict[str, ShadowTask] = {}
        self._load_active_shadows()

    def _load_active_shadows(self) -> None:
        """Load active shadows from disk."""
        for status_dir in ["pending", "running"]:
            status_path = SHADOW_ROOT / status_dir
            if status_path.exists():
                for path in status_path.glob("*.json"):
                    try:
                        data = json.loads(path.read_text())
                        task = ShadowTask.from_dict(data)
                        self.active_shadows[task.shadow_id] = task
                    except Exception:
                        pass  # Skip malformed files

    def _generate_shadow_id(self, ticket_id: str) -> str:
        """Generate a unique shadow ID."""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        hash_input = f"{ticket_id}{timestamp}{random.randint(0, 9999)}"
        hash_suffix = hashlib.sha256(hash_input.encode()).hexdigest()[:8]
        return f"SHADOW-{timestamp}-{hash_suffix}"

    def _get_shadow_path(self, shadow_id: str, status: ShadowStatus) -> Path:
        """Get the file path for a shadow task."""
        status_dir = status.value
        return SHADOW_ROOT / status_dir / f"{shadow_id}.json"

    def _save_shadow(self, task: ShadowTask) -> None:
        """Save shadow task to disk."""
        # Ensure directory exists
        status_dir = SHADOW_ROOT / task.status.value
        status_dir.mkdir(parents=True, exist_ok=True)

        path = self._get_shadow_path(task.shadow_id, task.status)

        # Atomic write
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(task.to_dict(), indent=2))
        tmp_path.rename(path)

    def _move_shadow(self, task: ShadowTask, old_status: ShadowStatus) -> None:
        """Move shadow task from one status directory to another."""
        old_path = self._get_shadow_path(task.shadow_id, old_status)
        if old_path.exists():
            old_path.unlink()
        self._save_shadow(task)

    def assign_shadow(self, ticket_id: str, original_output: str) -> str:
        """
        Assign a shadow task.

        Args:
            ticket_id: The ticket being shadowed
            original_output: Output from the original worker

        Returns:
            shadow_id: Unique ID for tracking the shadow task
        """
        shadow_id = self._generate_shadow_id(ticket_id)

        task = ShadowTask(
            shadow_id=shadow_id,
            ticket_id=ticket_id,
            original_output=original_output,
            status=ShadowStatus.PENDING,
        )

        self.active_shadows[shadow_id] = task
        self._save_shadow(task)

        # Emit Grid event
        publish_event(
            "shadow.assigned",
            {
                "shadow_id": shadow_id,
                "ticket_id": ticket_id,
                "original_output_length": len(original_output),
            },
        )

        return shadow_id

    def start_shadow(self, shadow_id: str) -> bool:
        """
        Mark a shadow task as running.

        Args:
            shadow_id: The shadow task to start

        Returns:
            True if started, False if not found
        """
        task = self.active_shadows.get(shadow_id)
        if not task:
            return False

        old_status = task.status
        task.status = ShadowStatus.RUNNING
        self._move_shadow(task, old_status)
        return True

    def record_shadow_output(self, shadow_id: str, output: str) -> bool:
        """
        Record shadow worker's output.

        Args:
            shadow_id: The shadow task
            output: Shadow worker's output

        Returns:
            True if recorded, False if not found
        """
        task = self.active_shadows.get(shadow_id)
        if not task:
            # Try loading from disk
            task = self._load_shadow_from_disk(shadow_id)
            if not task:
                return False
            self.active_shadows[shadow_id] = task

        old_status = task.status
        task.shadow_output = output
        task.status = ShadowStatus.COMPLETED
        task.completed_at = datetime.now().isoformat()

        self._move_shadow(task, old_status)

        # Emit Grid event
        publish_event(
            "shadow.completed",
            {
                "shadow_id": shadow_id,
                "ticket_id": task.ticket_id,
                "shadow_output_length": len(output),
            },
        )

        return True

    def _load_shadow_from_disk(self, shadow_id: str) -> Optional[ShadowTask]:
        """Load a shadow task from disk by checking all status directories."""
        for status in ShadowStatus:
            path = self._get_shadow_path(shadow_id, status)
            if path.exists():
                try:
                    data = json.loads(path.read_text())
                    return ShadowTask.from_dict(data)
                except Exception:
                    pass
        return None

    def compare(self, shadow_id: str) -> dict:
        """
        Compare original and shadow outputs.

        Args:
            shadow_id: The shadow task to compare

        Returns:
            Comparison result with divergence score and details
        """
        task = self.active_shadows.get(shadow_id)
        if not task:
            task = self._load_shadow_from_disk(shadow_id)
            if not task:
                return {"error": f"Shadow task not found: {shadow_id}"}
            self.active_shadows[shadow_id] = task

        if task.shadow_output is None:
            return {"error": "Shadow output not yet recorded", "shadow_id": shadow_id}

        # Calculate divergence score
        divergence_score = self._calculate_divergence(
            task.original_output, task.shadow_output
        )

        # Detailed comparison
        details = self._detailed_comparison(task.original_output, task.shadow_output)

        # Update task
        old_status = task.status
        task.divergence_score = divergence_score
        task.comparison_details = details

        if divergence_score > DIVERGENCE_THRESHOLD:
            task.status = ShadowStatus.DIVERGED

            # Emit divergence event
            publish_event(
                "shadow.divergence",
                {
                    "shadow_id": shadow_id,
                    "ticket_id": task.ticket_id,
                    "divergence_score": divergence_score,
                    "threshold": DIVERGENCE_THRESHOLD,
                    "details": details,
                },
            )
        else:
            task.status = ShadowStatus.MATCHED

        self._move_shadow(task, old_status)

        # Remove from active (completed)
        if shadow_id in self.active_shadows:
            del self.active_shadows[shadow_id]

        return {
            "shadow_id": shadow_id,
            "ticket_id": task.ticket_id,
            "divergence_score": divergence_score,
            "threshold": DIVERGENCE_THRESHOLD,
            "status": task.status.value,
            "details": details,
        }

    def _calculate_divergence(self, original: str, shadow: str) -> float:
        """
        Calculate divergence score between two outputs.

        Returns:
            Score from 0.0 (identical) to 1.0 (completely different)
        """
        if not original and not shadow:
            return 0.0
        if not original or not shadow:
            return 1.0

        # Use SequenceMatcher for text similarity
        similarity = SequenceMatcher(None, original, shadow).ratio()

        # Divergence is inverse of similarity
        return 1.0 - similarity

    def _detailed_comparison(self, original: str, shadow: str) -> dict:
        """
        Generate detailed comparison between outputs.

        Returns:
            Dictionary with comparison details
        """
        original_lines = original.split("\n") if original else []
        shadow_lines = shadow.split("\n") if shadow else []

        # Line-level analysis
        original_set = set(original_lines)
        shadow_set = set(shadow_lines)

        common_lines = original_set & shadow_set
        original_only = original_set - shadow_set
        shadow_only = shadow_set - original_set

        # Word-level analysis
        original_words = set(original.split()) if original else set()
        shadow_words = set(shadow.split()) if shadow else set()

        common_words = original_words & shadow_words
        total_words = original_words | shadow_words

        word_overlap = len(common_words) / len(total_words) if total_words else 1.0

        # Character-level stats
        original_length = len(original) if original else 0
        shadow_length = len(shadow) if shadow else 0
        length_ratio = min(original_length, shadow_length) / max(
            original_length, shadow_length, 1
        )

        return {
            "original_line_count": len(original_lines),
            "shadow_line_count": len(shadow_lines),
            "common_lines": len(common_lines),
            "original_only_lines": len(original_only),
            "shadow_only_lines": len(shadow_only),
            "word_overlap": round(word_overlap, 3),
            "length_ratio": round(length_ratio, 3),
            "original_length": original_length,
            "shadow_length": shadow_length,
        }

    def get_shadow(self, shadow_id: str) -> Optional[ShadowTask]:
        """Get shadow task by ID."""
        task = self.active_shadows.get(shadow_id)
        if task:
            return task
        return self._load_shadow_from_disk(shadow_id)

    def list_active(self) -> list[ShadowTask]:
        """List active shadow tasks (pending or running)."""
        return list(self.active_shadows.values())

    def list_by_status(self, status: ShadowStatus) -> list[ShadowTask]:
        """List shadow tasks by status."""
        tasks = []
        status_dir = SHADOW_ROOT / status.value
        if status_dir.exists():
            for path in status_dir.glob("*.json"):
                try:
                    data = json.loads(path.read_text())
                    tasks.append(ShadowTask.from_dict(data))
                except Exception:
                    pass
        return tasks

    def should_shadow(self, ticket: dict) -> bool:
        """
        Determine if a ticket should get a shadow worker.

        Args:
            ticket: Ticket dictionary with 'priority' field

        Returns:
            True if ticket should be shadowed
        """
        priority = ticket.get("priority", "P3")

        # P0/P1 tickets always get shadows
        if priority in ("P0", "P1"):
            return True

        # Sample P2 tickets at configured rate
        if priority == "P2":
            return random.random() < SHADOW_P2_SAMPLE_RATE

        # P3+ no shadows
        return False

    def stats(self) -> dict:
        """Get shadow system statistics."""
        stats = {
            "active": len(self.active_shadows),
            "by_status": {},
            "total_divergences": 0,
            "total_matches": 0,
            "avg_divergence_score": 0.0,
        }

        divergence_scores = []

        for status in ShadowStatus:
            tasks = self.list_by_status(status)
            stats["by_status"][status.value] = len(tasks)

            if status == ShadowStatus.DIVERGED:
                stats["total_divergences"] = len(tasks)
                for task in tasks:
                    divergence_scores.append(task.divergence_score)
            elif status == ShadowStatus.MATCHED:
                stats["total_matches"] = len(tasks)
                for task in tasks:
                    divergence_scores.append(task.divergence_score)

        if divergence_scores:
            stats["avg_divergence_score"] = round(
                sum(divergence_scores) / len(divergence_scores), 3
            )

        return stats


# Global instance
_manager: Optional[ShadowManager] = None


def get_shadow_manager() -> ShadowManager:
    """Get or create singleton ShadowManager."""
    global _manager
    if _manager is None:
        _manager = ShadowManager()
    return _manager


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Shadow Worker System - Active parallel verification",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s list                         # List active shadows
  %(prog)s list --status diverged       # List diverged shadows
  %(prog)s show SHADOW-123              # Show shadow details
  %(prog)s stats                        # Show statistics
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # list command
    list_parser = subparsers.add_parser("list", help="List shadow tasks")
    list_parser.add_argument(
        "--status",
        "-s",
        choices=[s.value for s in ShadowStatus],
        help="Filter by status",
    )
    list_parser.add_argument(
        "--active", "-a", action="store_true", help="Show only active (pending/running)"
    )

    # show command
    show_parser = subparsers.add_parser("show", help="Show shadow task details")
    show_parser.add_argument("shadow_id", help="Shadow ID to show")

    # stats command
    subparsers.add_parser("stats", help="Show shadow system statistics")

    args = parser.parse_args()
    manager = get_shadow_manager()

    if args.command == "list":
        if args.active:
            tasks = manager.list_active()
            print(f"Active shadow tasks ({len(tasks)}):")
        elif args.status:
            status = ShadowStatus(args.status)
            tasks = manager.list_by_status(status)
            print(f"Shadow tasks with status '{args.status}' ({len(tasks)}):")
        else:
            # Show all
            tasks = []
            for status in ShadowStatus:
                tasks.extend(manager.list_by_status(status))
            print(f"All shadow tasks ({len(tasks)}):")

        if not tasks:
            print("  (none)")
        else:
            for task in tasks:
                status_icon = {
                    ShadowStatus.PENDING: "PEND",
                    ShadowStatus.RUNNING: "RUN",
                    ShadowStatus.COMPLETED: "DONE",
                    ShadowStatus.DIVERGED: "DIV!",
                    ShadowStatus.MATCHED: "MATCH",
                }.get(task.status, "???")

                divergence_str = (
                    f" [{task.divergence_score:.1%}]"
                    if task.status
                    in (ShadowStatus.DIVERGED, ShadowStatus.MATCHED)
                    else ""
                )

                print(f"  [{status_icon}] {task.shadow_id}: {task.ticket_id}{divergence_str}")

    elif args.command == "show":
        task = manager.get_shadow(args.shadow_id)
        if task:
            print(json.dumps(task.to_dict(), indent=2))
        else:
            print(f"Shadow task not found: {args.shadow_id}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "stats":
        stats = manager.stats()
        print("Shadow System Statistics")
        print("=" * 40)
        print(f"  Active:      {stats['active']}")
        print(f"  Divergences: {stats['total_divergences']}")
        print(f"  Matches:     {stats['total_matches']}")
        print(f"  Avg Score:   {stats['avg_divergence_score']:.1%}")
        print()
        print("By Status:")
        for status, count in stats["by_status"].items():
            print(f"  {status:12} {count}")


if __name__ == "__main__":
    main()
