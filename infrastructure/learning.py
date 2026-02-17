#!/usr/bin/env python3
"""
Infrastructure Learning Loop

Records outcomes from all buildings and identifies patterns for continuous improvement.
"""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class Outcome:
    """An outcome record for learning."""

    id: str
    building: str
    work_item_id: str
    success: bool
    context: dict
    metrics: dict
    timestamp: datetime
    root_cause: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON/DB storage."""
        d = asdict(self)
        d["timestamp"] = self.timestamp.isoformat()
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Outcome":
        """Create from dictionary."""
        data = data.copy()
        data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


class LearningLoop:
    """
    Learning Loop - Records outcomes and identifies patterns.

    Persists outcomes to SQLite database for analysis.
    """

    DEFAULT_DB_PATH = (
        Path.home() / ".autonomous" / "paradise-city" / "infrastructure" / "outcomes.db"
    )

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize the Learning Loop.

        Args:
            db_path: Path to SQLite database. Defaults to ~/.autonomous/paradise-city/infrastructure/outcomes.db
        """
        self.db_path = (
            Path(db_path) if isinstance(db_path, str) else (db_path or self.DEFAULT_DB_PATH)
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize SQLite database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS outcomes (
                id TEXT PRIMARY KEY,
                building TEXT NOT NULL,
                work_item_id TEXT NOT NULL,
                success INTEGER NOT NULL,
                context TEXT NOT NULL,
                metrics TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                root_cause TEXT
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_building ON outcomes(building)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON outcomes(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_success ON outcomes(success)
        """)
        conn.commit()
        conn.close()

    def record_outcome(self, outcome: Outcome) -> None:
        """
        Record an outcome for learning.

        Args:
            outcome: The outcome to record
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO outcomes
            (id, building, work_item_id, success, context, metrics, timestamp, root_cause)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                outcome.id,
                outcome.building,
                outcome.work_item_id,
                1 if outcome.success else 0,
                json.dumps(outcome.context),
                json.dumps(outcome.metrics),
                outcome.timestamp.isoformat(),
                outcome.root_cause,
            ),
        )
        conn.commit()
        conn.close()

    def identify_patterns(self, building: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Identify patterns in outcomes.

        Args:
            building: Optional building filter

        Returns:
            List of pattern dictionaries with frequency, success_rate, etc.
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if building:
            cursor.execute(
                """
                SELECT
                    building,
                    COUNT(*) as count,
                    SUM(success) as successes,
                    AVG(success) as success_rate
                FROM outcomes
                WHERE building = ?
                GROUP BY building
            """,
                (building,),
            )
        else:
            cursor.execute("""
                SELECT
                    building,
                    COUNT(*) as count,
                    SUM(success) as successes,
                    AVG(success) as success_rate
                FROM outcomes
                GROUP BY building
            """)

        patterns = []
        for row in cursor.fetchall():
            patterns.append(
                {
                    "building": row[0],
                    "total_outcomes": row[1],
                    "successes": row[2],
                    "success_rate": row[3],
                }
            )

        conn.close()
        return patterns

    def generate_recommendations(self) -> List[str]:
        """
        Generate improvement recommendations based on patterns.

        Returns:
            List of recommendation strings
        """
        patterns = self.identify_patterns()
        recommendations = []

        for pattern in patterns:
            success_rate = pattern.get("success_rate", 0.0)
            building = pattern.get("building", "unknown")

            if success_rate < 0.5:
                recommendations.append(
                    f"{building}: Low success rate ({success_rate:.1%}). "
                    "Review common failure patterns."
                )
            elif success_rate > 0.9:
                recommendations.append(
                    f"{building}: High success rate ({success_rate:.1%}). "
                    "Consider documenting best practices."
                )

        # Check for buildings with no outcomes (V3 architecture)
        all_buildings = {
            "factory",
            "postal",
            "testtrack",
            "repairshop",
            "controltower",
            "port",
            "customs",
            "immigration",
            "embassy",
            "rnd",
            "museum",
            "infrastructure",
            "locksmith",
            "memory",
            "streetsweeper",
        }
        recorded_buildings = {p["building"] for p in patterns}
        missing = all_buildings - recorded_buildings
        if missing:
            recommendations.append(
                f"Buildings with no recorded outcomes: {', '.join(missing)}. "
                "Consider adding outcome recording."
            )

        return recommendations

    def subscribe_to_grid(self) -> None:
        """
        Subscribe to Grid events to auto-capture learnings from ticket outcomes.

        Best-effort subscription - doesn't fail if Grid unavailable.
        """
        try:
            from controltower.grid import Grid

            grid = Grid()

            # Subscribe to ticket completion events
            @grid.subscribe("factory.ticket.completed")
            async def on_ticket_completed(event):
                """Extract learning from completed ticket."""
                try:
                    ticket_id = event.data.get("ticket_id", "unknown")
                    status = event.data.get("status", "unknown")
                    duration_ms = event.data.get("duration_ms", 0)

                    # Record as outcome
                    outcome = Outcome(
                        id=f"OUT-{ticket_id}",
                        building=event.source or "unknown",
                        work_item_id=ticket_id,
                        success=(status == "completed"),
                        context={"status": status},
                        metrics={"duration_ms": duration_ms},
                        timestamp=event.timestamp,
                    )
                    self.record_outcome(outcome)
                except Exception:
                    pass  # Best-effort, don't fail

            # Subscribe to ticket failure events
            @grid.subscribe("factory.ticket.failed")
            async def on_ticket_failed(event):
                """Extract learning from failed ticket."""
                try:
                    ticket_id = event.data.get("ticket_id", "unknown")
                    error = event.data.get("error", "Unknown error")

                    # Record as failed outcome
                    outcome = Outcome(
                        id=f"OUT-{ticket_id}",
                        building=event.source or "unknown",
                        work_item_id=ticket_id,
                        success=False,
                        context={"error": error},
                        metrics={},
                        timestamp=event.timestamp,
                        root_cause=error,
                    )
                    self.record_outcome(outcome)
                except Exception:
                    pass  # Best-effort, don't fail

        except Exception:
            # Grid subscription is best-effort, don't fail if unavailable
            pass

    def get_outcomes(
        self,
        building: Optional[str] = None,
        success: Optional[bool] = None,
        limit: int = 100,
    ) -> List[Outcome]:
        """
        Retrieve outcomes with optional filters.

        Args:
            building: Filter by building
            success: Filter by success (True/False)
            limit: Maximum number of outcomes to return

        Returns:
            List of Outcome objects
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        query = "SELECT * FROM outcomes WHERE 1=1"
        params = []

        if building:
            query += " AND building = ?"
            params.append(building)

        if success is not None:
            query += " AND success = ?"
            params.append(1 if success else 0)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        outcomes = []
        for row in cursor.fetchall():
            outcomes.append(
                Outcome(
                    id=row[0],
                    building=row[1],
                    work_item_id=row[2],
                    success=bool(row[3]),
                    context=json.loads(row[4]),
                    metrics=json.loads(row[5]),
                    timestamp=datetime.fromisoformat(row[6]),
                    root_cause=row[7],
                )
            )

        conn.close()
        return outcomes


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Infrastructure Learning Loop")
    parser.add_argument("command", choices=["record", "patterns", "recommendations", "list"])
    parser.add_argument("--building", help="Filter by building")
    parser.add_argument("--success", action="store_true", help="Filter successful outcomes")
    parser.add_argument("--failure", action="store_true", help="Filter failed outcomes")
    parser.add_argument("--limit", type=int, default=100, help="Limit results")

    args = parser.parse_args()
    loop = LearningLoop()

    if args.command == "record":
        # Record a new outcome (for testing)
        from datetime import datetime, timezone

        outcome = Outcome(
            id=f"OUT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
            building=args.building or "test",
            work_item_id="TEST-001",
            success=True,
            context={"test": True},
            metrics={"duration_ms": 100},
            timestamp=datetime.now(timezone.utc),
        )
        loop.record_outcome(outcome)
        print(f"Recorded outcome: {outcome.id}")

    elif args.command == "patterns":
        patterns = loop.identify_patterns(building=args.building)
        for p in patterns:
            print(
                f"{p['building']}: {p['total_outcomes']} outcomes, "
                f"{p['success_rate']:.1%} success rate"
            )

    elif args.command == "recommendations":
        recs = loop.generate_recommendations()
        for rec in recs:
            print(f"- {rec}")

    elif args.command == "list":
        success_filter = None
        if args.success:
            success_filter = True
        elif args.failure:
            success_filter = False

        outcomes = loop.get_outcomes(
            building=args.building,
            success=success_filter,
            limit=args.limit,
        )
        for outcome in outcomes:
            status = "✓" if outcome.success else "✗"
            print(
                f"{status} {outcome.id} [{outcome.building}] {outcome.work_item_id} "
                f"@ {outcome.timestamp.isoformat()}"
            )


if __name__ == "__main__":
    main()
