#!/usr/bin/env python3
"""
Feedback Module - Tracks task outcomes and adjusts routing.

Collects success/failure rates and recommends routing adjustments.
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from collections import defaultdict


@dataclass
class TaskOutcome:
    """Record of a task execution outcome."""
    task_id: str
    building: str
    task_type: str
    model: str
    provider: str
    tier: str
    success: bool
    cost: float
    duration_seconds: float
    error: Optional[str]
    timestamp: datetime


@dataclass
class SuccessRate:
    """Success rate for a model/task combination."""
    model: str
    task_type: str
    total: int
    successes: int
    failures: int
    rate: float
    avg_cost: float
    avg_duration: float


@dataclass
class RoutingAdjustment:
    """Recommended routing adjustment."""
    task_type: str
    current_model: str
    recommended_model: str
    reason: str
    confidence: float


class Feedback:
    """
    Tracks outcomes and provides feedback for routing improvements.

    Uses SQLite for persistent storage.
    """

    DB_PATH = Path.home() / ".autonomous" / "paradise-city" / "controltower" / "feedback.db"

    # Thresholds
    MIN_SAMPLES = 5  # Minimum samples before making recommendations
    FAILURE_THRESHOLD = 0.3  # Failure rate that triggers adjustment
    SUCCESS_THRESHOLD = 0.9  # Success rate that allows downgrade

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize feedback tracker.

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
                CREATE TABLE IF NOT EXISTS outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT UNIQUE NOT NULL,
                    building TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    model TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    cost REAL NOT NULL,
                    duration_seconds REAL NOT NULL,
                    error TEXT,
                    timestamp TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_outcomes_model
                ON outcomes(model, task_type)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_outcomes_building
                ON outcomes(building)
            """)

    def record_outcome(
        self,
        task_id: str,
        building: str,
        task_type: str,
        model: str,
        provider: str,
        tier: str,
        success: bool,
        cost: float = 0.0,
        duration_seconds: float = 0.0,
        error: Optional[str] = None,
    ) -> None:
        """
        Record a task outcome.

        Args:
            task_id: Unique task identifier
            building: Building that executed the task
            task_type: Type of task
            model: Model used
            provider: Provider (claude, gemini, ollama)
            tier: Tier used (fast, balanced, powerful)
            success: Whether task succeeded
            cost: Cost in dollars
            duration_seconds: Execution duration
            error: Error message if failed
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO outcomes
                (task_id, building, task_type, model, provider, tier,
                 success, cost, duration_seconds, error, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task_id, building, task_type, model, provider, tier,
                1 if success else 0, cost, duration_seconds, error,
                datetime.now(timezone.utc).isoformat(),
            ))

    def get_outcomes(
        self,
        building: Optional[str] = None,
        task_type: Optional[str] = None,
        model: Optional[str] = None,
        limit: int = 100,
    ) -> list[TaskOutcome]:
        """
        Get task outcomes with optional filters.

        Args:
            building: Filter by building
            task_type: Filter by task type
            model: Filter by model
            limit: Maximum results

        Returns:
            List of TaskOutcome records
        """
        conditions = []
        params = []

        if building:
            conditions.append("building = ?")
            params.append(building)
        if task_type:
            conditions.append("task_type = ?")
            params.append(task_type)
        if model:
            conditions.append("model = ?")
            params.append(model)

        where = " AND ".join(conditions) if conditions else "1=1"
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(f"""
                SELECT * FROM outcomes
                WHERE {where}
                ORDER BY timestamp DESC
                LIMIT ?
            """, params)

            return [
                TaskOutcome(
                    task_id=row["task_id"],
                    building=row["building"],
                    task_type=row["task_type"],
                    model=row["model"],
                    provider=row["provider"],
                    tier=row["tier"],
                    success=bool(row["success"]),
                    cost=row["cost"],
                    duration_seconds=row["duration_seconds"],
                    error=row["error"],
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                )
                for row in cursor.fetchall()
            ]

    def get_success_rates(
        self,
        min_samples: Optional[int] = None,
    ) -> list[SuccessRate]:
        """
        Calculate success rates by model and task type.

        Args:
            min_samples: Minimum samples required

        Returns:
            List of SuccessRate records
        """
        min_samples = min_samples or self.MIN_SAMPLES

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    model,
                    task_type,
                    COUNT(*) as total,
                    SUM(success) as successes,
                    AVG(cost) as avg_cost,
                    AVG(duration_seconds) as avg_duration
                FROM outcomes
                GROUP BY model, task_type
                HAVING COUNT(*) >= ?
                ORDER BY model, task_type
            """, (min_samples,))

            return [
                SuccessRate(
                    model=row[0],
                    task_type=row[1],
                    total=row[2],
                    successes=row[3],
                    failures=row[2] - row[3],
                    rate=row[3] / row[2] if row[2] > 0 else 0.0,
                    avg_cost=row[4] or 0.0,
                    avg_duration=row[5] or 0.0,
                )
                for row in cursor.fetchall()
            ]

    def get_recommended_adjustments(self) -> list[RoutingAdjustment]:
        """
        Get recommended routing adjustments based on outcomes.

        Returns:
            List of recommended adjustments
        """
        adjustments = []
        rates = self.get_success_rates()

        # Group by task type
        by_task: dict[str, list[SuccessRate]] = defaultdict(list)
        for rate in rates:
            by_task[rate.task_type].append(rate)

        # Tier order for upgrades/downgrades
        tier_order = ["haiku", "sonnet", "opus"]

        for task_type, task_rates in by_task.items():
            # Sort by rate descending
            task_rates.sort(key=lambda r: r.rate, reverse=True)

            for rate in task_rates:
                # High failure rate -> recommend upgrade
                if rate.rate < (1 - self.FAILURE_THRESHOLD):
                    try:
                        current_idx = tier_order.index(rate.model)
                        if current_idx < len(tier_order) - 1:
                            next_model = tier_order[current_idx + 1]
                            adjustments.append(RoutingAdjustment(
                                task_type=task_type,
                                current_model=rate.model,
                                recommended_model=next_model,
                                reason=f"High failure rate ({rate.rate:.1%})",
                                confidence=min(1.0, rate.total / 20),
                            ))
                    except ValueError:
                        pass

                # Very high success rate + high cost -> consider downgrade
                elif rate.rate >= self.SUCCESS_THRESHOLD and rate.avg_cost > 0.01:
                    try:
                        current_idx = tier_order.index(rate.model)
                        if current_idx > 0:
                            prev_model = tier_order[current_idx - 1]
                            adjustments.append(RoutingAdjustment(
                                task_type=task_type,
                                current_model=rate.model,
                                recommended_model=prev_model,
                                reason=f"High success ({rate.rate:.1%}), potential cost savings",
                                confidence=min(1.0, rate.total / 30),
                            ))
                    except ValueError:
                        pass

        return adjustments

    def get_stats(self) -> dict:
        """Get overall feedback statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(success) as successes,
                    SUM(cost) as total_cost,
                    AVG(duration_seconds) as avg_duration
                FROM outcomes
            """)
            row = cursor.fetchone()

            return {
                "total_tasks": row[0] or 0,
                "total_successes": row[1] or 0,
                "success_rate": (row[1] / row[0]) if row[0] else 0.0,
                "total_cost": row[2] or 0.0,
                "avg_duration": row[3] or 0.0,
            }


# Singleton instance
_feedback: Optional[Feedback] = None


def get_feedback() -> Feedback:
    """Get or create singleton Feedback instance."""
    global _feedback
    if _feedback is None:
        _feedback = Feedback()
    return _feedback


def reset_feedback() -> None:
    """Reset singleton instance."""
    global _feedback
    _feedback = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Feedback Module")
    subparsers = parser.add_subparsers(dest="command")

    # stats command
    subparsers.add_parser("stats", help="Show feedback statistics")

    # rates command
    rates_parser = subparsers.add_parser("rates", help="Show success rates")
    rates_parser.add_argument("--min", type=int, default=5, help="Minimum samples")

    # adjustments command
    subparsers.add_parser("adjustments", help="Show recommended adjustments")

    # record command
    record_parser = subparsers.add_parser("record", help="Record an outcome")
    record_parser.add_argument("task_id", help="Task ID")
    record_parser.add_argument("--building", "-b", required=True)
    record_parser.add_argument("--task-type", "-t", required=True)
    record_parser.add_argument("--model", "-m", required=True)
    record_parser.add_argument("--provider", "-p", required=True)
    record_parser.add_argument("--tier", required=True)
    record_parser.add_argument("--success", action="store_true")
    record_parser.add_argument("--cost", type=float, default=0.0)
    record_parser.add_argument("--duration", type=float, default=0.0)

    args = parser.parse_args()

    feedback = get_feedback()

    if args.command == "stats":
        stats = feedback.get_stats()
        print("Feedback Statistics:")
        print(f"  Total Tasks: {stats['total_tasks']}")
        print(f"  Successes: {stats['total_successes']}")
        print(f"  Success Rate: {stats['success_rate']:.1%}")
        print(f"  Total Cost: ${stats['total_cost']:.4f}")
        print(f"  Avg Duration: {stats['avg_duration']:.1f}s")

    elif args.command == "rates":
        rates = feedback.get_success_rates(min_samples=args.min)
        if rates:
            print("Success Rates (min {} samples):".format(args.min))
            for rate in rates:
                print(f"  {rate.model}/{rate.task_type}: {rate.rate:.1%} ({rate.total} tasks)")
        else:
            print("No rates available (need more samples)")

    elif args.command == "adjustments":
        adjustments = feedback.get_recommended_adjustments()
        if adjustments:
            print("Recommended Adjustments:")
            for adj in adjustments:
                print(f"  {adj.task_type}: {adj.current_model} → {adj.recommended_model}")
                print(f"    Reason: {adj.reason} (confidence: {adj.confidence:.0%})")
        else:
            print("No adjustments recommended")

    elif args.command == "record":
        feedback.record_outcome(
            task_id=args.task_id,
            building=args.building,
            task_type=args.task_type,
            model=args.model,
            provider=args.provider,
            tier=args.tier,
            success=args.success,
            cost=args.cost,
            duration_seconds=args.duration,
        )
        print(f"Recorded outcome for {args.task_id}")

    else:
        parser.print_help()
