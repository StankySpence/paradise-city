#!/usr/bin/env python3
"""
Trust Management - Tracks and adjusts trust levels for agents and buildings.

Implements the Kitchen Protocol trust ladder:
- L0: Review everything
- L1: Review P1+ priority
- L2: Review P0 only
- L3: Exceptions only
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from pathlib import Path
from typing import Optional


class TrustLevel(IntEnum):
    """Trust levels from Kitchen Protocol."""
    L0 = 0  # Review everything
    L1 = 1  # Review P1+
    L2 = 2  # Review P0 only
    L3 = 3  # Exceptions only


@dataclass
class TrustRecord:
    """Trust record for an entity."""
    entity_id: str  # Agent or building ID
    entity_type: str  # "agent" or "building"
    level: TrustLevel
    total_tasks: int
    successes: int
    failures: int
    success_rate: float
    last_outcome: Optional[str]  # "success" or "failure"
    last_updated: datetime


@dataclass
class ReviewRequirement:
    """Review requirements for a trust level."""
    level: TrustLevel
    review_all: bool
    min_priority: Optional[int]  # P0=0, P1=1, P2=2
    description: str


# Review requirements by trust level
REVIEW_REQUIREMENTS = {
    TrustLevel.L0: ReviewRequirement(
        level=TrustLevel.L0,
        review_all=True,
        min_priority=None,
        description="Review everything",
    ),
    TrustLevel.L1: ReviewRequirement(
        level=TrustLevel.L1,
        review_all=False,
        min_priority=1,  # P1 and above
        description="Review P1+ priority tasks",
    ),
    TrustLevel.L2: ReviewRequirement(
        level=TrustLevel.L2,
        review_all=False,
        min_priority=0,  # P0 only
        description="Review P0 (critical) tasks only",
    ),
    TrustLevel.L3: ReviewRequirement(
        level=TrustLevel.L3,
        review_all=False,
        min_priority=None,  # No automatic review
        description="Exceptions only - agent is trusted",
    ),
}


class TrustManager:
    """
    Manages trust levels for agents and buildings.

    Trust automatically adjusts based on outcome patterns.
    """

    DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "trust.db"

    # Thresholds for trust level changes
    UPGRADE_THRESHOLD = 0.95  # Success rate to upgrade
    DOWNGRADE_THRESHOLD = 0.80  # Success rate that triggers downgrade
    MIN_TASKS_FOR_UPGRADE = 10  # Minimum tasks before upgrade
    CONSECUTIVE_FAILURES_DOWNGRADE = 3  # Failures in a row to downgrade

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize trust manager.

        Args:
            db_path: Optional custom database path
        """
        self.db_path = Path(db_path) if db_path else self.DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trust (
                    entity_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    level INTEGER NOT NULL DEFAULT 0,
                    total_tasks INTEGER NOT NULL DEFAULT 0,
                    successes INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0,
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    last_outcome TEXT,
                    last_updated TEXT NOT NULL
                )
            """)

    def get_level(self, entity_id: str) -> TrustLevel:
        """
        Get trust level for an entity.

        Args:
            entity_id: Agent or building ID

        Returns:
            TrustLevel (defaults to L0 if not found)
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT level FROM trust WHERE entity_id = ?",
                (entity_id,)
            )
            row = cursor.fetchone()
            if row:
                return TrustLevel(row[0])
            return TrustLevel.L0

    def get_record(self, entity_id: str) -> Optional[TrustRecord]:
        """
        Get full trust record for an entity.

        Args:
            entity_id: Agent or building ID

        Returns:
            TrustRecord or None
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM trust WHERE entity_id = ?",
                (entity_id,)
            )
            row = cursor.fetchone()
            if row:
                total = row["total_tasks"]
                return TrustRecord(
                    entity_id=row["entity_id"],
                    entity_type=row["entity_type"],
                    level=TrustLevel(row["level"]),
                    total_tasks=total,
                    successes=row["successes"],
                    failures=row["failures"],
                    success_rate=row["successes"] / total if total > 0 else 0.0,
                    last_outcome=row["last_outcome"],
                    last_updated=datetime.fromisoformat(row["last_updated"]),
                )
            return None

    def record_outcome(
        self,
        entity_id: str,
        outcome: str,  # "success" or "failure"
        entity_type: str = "agent",
    ) -> TrustLevel:
        """
        Record an outcome and update trust.

        Args:
            entity_id: Agent or building ID
            outcome: "success" or "failure"
            entity_type: Type of entity

        Returns:
            New trust level
        """
        is_success = outcome.lower() == "success"
        now = datetime.now(timezone.utc).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            # Get current record
            cursor = conn.execute(
                "SELECT * FROM trust WHERE entity_id = ?",
                (entity_id,)
            )
            row = cursor.fetchone()

            if row:
                # Update existing
                level = row[2]
                total = row[3] + 1
                successes = row[4] + (1 if is_success else 0)
                failures = row[5] + (0 if is_success else 1)
                consecutive = 0 if is_success else row[6] + 1

                # Check for trust adjustment
                new_level = self._calculate_new_level(
                    TrustLevel(level),
                    successes / total if total > 0 else 0.0,
                    total,
                    consecutive,
                )

                conn.execute("""
                    UPDATE trust SET
                        level = ?,
                        total_tasks = ?,
                        successes = ?,
                        failures = ?,
                        consecutive_failures = ?,
                        last_outcome = ?,
                        last_updated = ?
                    WHERE entity_id = ?
                """, (
                    new_level.value, total, successes, failures,
                    consecutive, outcome, now, entity_id,
                ))

                return new_level
            else:
                # Create new record
                conn.execute("""
                    INSERT INTO trust
                    (entity_id, entity_type, level, total_tasks, successes,
                     failures, consecutive_failures, last_outcome, last_updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entity_id, entity_type, TrustLevel.L0.value,
                    1, 1 if is_success else 0, 0 if is_success else 1,
                    0 if is_success else 1, outcome, now,
                ))

                return TrustLevel.L0

    def _calculate_new_level(
        self,
        current: TrustLevel,
        success_rate: float,
        total_tasks: int,
        consecutive_failures: int,
    ) -> TrustLevel:
        """
        Calculate new trust level based on metrics.

        Args:
            current: Current level
            success_rate: Success rate (0.0-1.0)
            total_tasks: Total task count
            consecutive_failures: Consecutive failures

        Returns:
            New trust level
        """
        # Immediate downgrade for consecutive failures
        if consecutive_failures >= self.CONSECUTIVE_FAILURES_DOWNGRADE:
            return max(TrustLevel.L0, TrustLevel(current.value - 1))

        # Downgrade for low success rate
        if success_rate < self.DOWNGRADE_THRESHOLD and total_tasks >= 5:
            return max(TrustLevel.L0, TrustLevel(current.value - 1))

        # Upgrade for high success rate with enough samples
        if (success_rate >= self.UPGRADE_THRESHOLD and
                total_tasks >= self.MIN_TASKS_FOR_UPGRADE):
            return min(TrustLevel.L3, TrustLevel(current.value + 1))

        return current

    def set_level(self, entity_id: str, level: TrustLevel) -> None:
        """
        Manually set trust level.

        Args:
            entity_id: Entity ID
            level: New trust level
        """
        now = datetime.now(timezone.utc).isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT entity_id FROM trust WHERE entity_id = ?",
                (entity_id,)
            )
            if cursor.fetchone():
                conn.execute(
                    "UPDATE trust SET level = ?, last_updated = ? WHERE entity_id = ?",
                    (level.value, now, entity_id)
                )
            else:
                conn.execute("""
                    INSERT INTO trust
                    (entity_id, entity_type, level, total_tasks, successes,
                     failures, consecutive_failures, last_outcome, last_updated)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (entity_id, "unknown", level.value, 0, 0, 0, 0, None, now))

    def get_review_requirements(self, level: TrustLevel) -> ReviewRequirement:
        """
        Get review requirements for a trust level.

        Args:
            level: Trust level

        Returns:
            ReviewRequirement
        """
        return REVIEW_REQUIREMENTS.get(level, REVIEW_REQUIREMENTS[TrustLevel.L0])

    def requires_review(
        self,
        entity_id: str,
        priority: int = 2,  # Default P2
    ) -> bool:
        """
        Check if task requires review based on entity trust.

        Args:
            entity_id: Entity ID
            priority: Task priority (P0=0, P1=1, P2=2)

        Returns:
            True if review required
        """
        level = self.get_level(entity_id)
        reqs = self.get_review_requirements(level)

        if reqs.review_all:
            return True

        if reqs.min_priority is not None:
            return priority <= reqs.min_priority

        return False

    def get_all_records(self) -> list[TrustRecord]:
        """Get all trust records."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("""
                SELECT * FROM trust ORDER BY level DESC, entity_id
            """)

            records = []
            for row in cursor.fetchall():
                total = row["total_tasks"]
                records.append(TrustRecord(
                    entity_id=row["entity_id"],
                    entity_type=row["entity_type"],
                    level=TrustLevel(row["level"]),
                    total_tasks=total,
                    successes=row["successes"],
                    failures=row["failures"],
                    success_rate=row["successes"] / total if total > 0 else 0.0,
                    last_outcome=row["last_outcome"],
                    last_updated=datetime.fromisoformat(row["last_updated"]),
                ))

            return records

    def get_stats(self) -> dict:
        """Get trust statistics."""
        records = self.get_all_records()

        by_level = {level: 0 for level in TrustLevel}
        for record in records:
            by_level[record.level] += 1

        return {
            "total_entities": len(records),
            "by_level": {f"L{level.value}": count for level, count in by_level.items()},
        }


# Singleton instance
_manager: Optional[TrustManager] = None


def get_trust_manager() -> TrustManager:
    """Get or create singleton TrustManager."""
    global _manager
    if _manager is None:
        _manager = TrustManager()
    return _manager


def reset_trust_manager() -> None:
    """Reset singleton instance."""
    global _manager
    _manager = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Trust Management")
    subparsers = parser.add_subparsers(dest="command")

    # status command
    subparsers.add_parser("status", help="Show trust status for all entities")

    # get command
    get_parser = subparsers.add_parser("get", help="Get trust level for entity")
    get_parser.add_argument("entity_id", help="Entity ID")

    # set command
    set_parser = subparsers.add_parser("set", help="Set trust level")
    set_parser.add_argument("entity_id", help="Entity ID")
    set_parser.add_argument("level", type=int, choices=[0, 1, 2, 3], help="Trust level (0-3)")

    # record command
    record_parser = subparsers.add_parser("record", help="Record an outcome")
    record_parser.add_argument("entity_id", help="Entity ID")
    record_parser.add_argument("outcome", choices=["success", "failure"])

    # requirements command
    req_parser = subparsers.add_parser("requirements", help="Show review requirements")
    req_parser.add_argument("level", type=int, choices=[0, 1, 2, 3], help="Trust level")

    args = parser.parse_args()

    manager = get_trust_manager()

    if args.command == "status":
        stats = manager.get_stats()
        print("Trust Status:")
        print(f"  Total Entities: {stats['total_entities']}")
        print("  By Level:")
        for level, count in stats['by_level'].items():
            print(f"    {level}: {count}")

        records = manager.get_all_records()
        if records:
            print("\nEntities:")
            for record in records:
                level_str = f"L{record.level.value}"
                print(f"  {record.entity_id}: {level_str} ({record.success_rate:.0%} success)")

    elif args.command == "get":
        level = manager.get_level(args.entity_id)
        record = manager.get_record(args.entity_id)

        print(f"Entity: {args.entity_id}")
        print(f"Level: L{level.value}")

        if record:
            print(f"Tasks: {record.total_tasks}")
            print(f"Success Rate: {record.success_rate:.1%}")
            print(f"Last Outcome: {record.last_outcome or 'N/A'}")

        reqs = manager.get_review_requirements(level)
        print(f"Review: {reqs.description}")

    elif args.command == "set":
        level = TrustLevel(args.level)
        manager.set_level(args.entity_id, level)
        print(f"Set {args.entity_id} to L{level.value}")

    elif args.command == "record":
        new_level = manager.record_outcome(args.entity_id, args.outcome)
        print(f"Recorded {args.outcome} for {args.entity_id}")
        print(f"New Level: L{new_level.value}")

    elif args.command == "requirements":
        level = TrustLevel(args.level)
        reqs = manager.get_review_requirements(level)
        print(f"L{level.value} Requirements:")
        print(f"  Review All: {reqs.review_all}")
        print(f"  Min Priority: P{reqs.min_priority}" if reqs.min_priority is not None else "  Min Priority: None")
        print(f"  Description: {reqs.description}")

    else:
        parser.print_help()
