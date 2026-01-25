#!/usr/bin/env python3
"""
Factory Trust Ladder Automation

Manages station trust levels (L0-L3) based on task success rates.
Higher trust = fewer reviews required = more autonomy.

Trust Levels:
- L0 (Probation): Everything reviewed - new stations or >5% failure rate
- L1 (Trusted): P1+ reviewed - <5% failure rate, 10+ tasks
- L2 (Senior): P0 only reviewed - <2% failure rate, 25+ tasks
- L3 (Expert): Exceptions only - <1% failure rate, 50+ tasks

Usage:
    python trust.py status                           # Show all station trust
    python trust.py status --station builder         # Show specific station
    python trust.py history --station builder        # Show trust change history
    python trust.py record --station builder --success
    python trust.py record --station builder --failure --ticket TKT-001
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum
from pathlib import Path
from typing import Optional


# Configuration paths
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
CONFIG_DIR = Path(__file__).parent / "config"
TRUST_DB = FACTORY_ROOT / "trust.db"


class TrustLevel(IntEnum):
    """Trust levels from lowest to highest autonomy."""
    L0 = 0  # Everything reviewed
    L1 = 1  # P1+ reviewed
    L2 = 2  # P0 only
    L3 = 3  # Exceptions only

    def __str__(self) -> str:
        names = {
            TrustLevel.L0: "L0 (Probation)",
            TrustLevel.L1: "L1 (Trusted)",
            TrustLevel.L2: "L2 (Senior)",
            TrustLevel.L3: "L3 (Expert)",
        }
        return names.get(self, f"L{self.value}")


@dataclass
class TrustConfig:
    """Trust configuration loaded from config/trust.json."""
    levels: dict
    review_requirements: dict
    demotion_threshold: int = 3
    window_days: int = 30
    cooldown_hours: int = 24

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "TrustConfig":
        """Load configuration from JSON file."""
        path = config_path or (CONFIG_DIR / "trust.json")
        if path.exists():
            data = json.loads(path.read_text())
            return cls(
                levels=data.get("levels", {}),
                review_requirements=data.get("review_requirements", {}),
                demotion_threshold=data.get("demotion_threshold", 3),
                window_days=data.get("window_days", 30),
                cooldown_hours=data.get("cooldown_hours", 24),
            )
        # Defaults
        return cls(
            levels={
                "L0": {"max_failure_rate": 1.0, "min_tasks": 0},
                "L1": {"max_failure_rate": 0.05, "min_tasks": 10},
                "L2": {"max_failure_rate": 0.02, "min_tasks": 25},
                "L3": {"max_failure_rate": 0.01, "min_tasks": 50},
            },
            review_requirements={
                "L0": ["P0", "P1", "P2", "P3"],
                "L1": ["P0", "P1"],
                "L2": ["P0"],
                "L3": [],
            },
        )


class TrustManager:
    """Manages trust levels for factory stations."""

    def __init__(self, db_path: Optional[Path] = None, config_path: Optional[Path] = None):
        self.db_path = db_path or TRUST_DB
        self.config = TrustConfig.load(config_path)
        self._ensure_dirs()
        self._init_db()

    def _ensure_dirs(self) -> None:
        """Create required directories."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "plates" / "success").mkdir(parents=True, exist_ok=True)
        (FACTORY_ROOT / "plates" / "failed").mkdir(parents=True, exist_ok=True)

    def _init_db(self) -> None:
        """Initialize SQLite database for trust tracking."""
        conn = sqlite3.connect(self.db_path)
        conn.executescript("""
            -- Current trust levels
            CREATE TABLE IF NOT EXISTS trust_levels (
                station TEXT PRIMARY KEY,
                level INTEGER DEFAULT 0,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            -- Task outcomes
            CREATE TABLE IF NOT EXISTS outcomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                station TEXT NOT NULL,
                success INTEGER NOT NULL,
                ticket_id TEXT,
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            -- Trust change history
            CREATE TABLE IF NOT EXISTS trust_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                station TEXT NOT NULL,
                old_level INTEGER NOT NULL,
                new_level INTEGER NOT NULL,
                reason TEXT,
                changed_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            -- Index for fast queries
            CREATE INDEX IF NOT EXISTS idx_outcomes_station_time
                ON outcomes(station, recorded_at);
        """)
        conn.commit()
        conn.close()

    def _get_conn(self) -> sqlite3.Connection:
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_level(self, station: str) -> TrustLevel:
        """Get current trust level for station."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT level FROM trust_levels WHERE station = ?",
            (station,)
        ).fetchone()
        conn.close()

        if row:
            return TrustLevel(row["level"])
        return TrustLevel.L0  # Default for new stations

    def record_outcome(self, station: str, success: bool, ticket_id: Optional[str] = None) -> dict:
        """
        Record task outcome and recalculate trust.

        Returns dict with:
            - recorded: True
            - station: station name
            - success: outcome
            - current_level: TrustLevel
            - promotion: TrustLevel if promoted, None otherwise
            - demotion: TrustLevel if demoted, None otherwise
        """
        conn = self._get_conn()

        # Record the outcome
        conn.execute(
            "INSERT INTO outcomes (station, success, ticket_id) VALUES (?, ?, ?)",
            (station, 1 if success else 0, ticket_id)
        )
        conn.commit()

        # Get current level
        current_level = self.get_level(station)
        result = {
            "recorded": True,
            "station": station,
            "success": success,
            "current_level": current_level,
            "promotion": None,
            "demotion": None,
        }

        # Check for promotion on success
        if success:
            new_level = self._check_promotion(station)
            if new_level and new_level > current_level:
                self._promote(station, new_level, "Met promotion criteria")
                result["promotion"] = new_level
                result["current_level"] = new_level

        # Check for demotion on failure
        else:
            consecutive_failures = self._get_consecutive_failures(station)
            if consecutive_failures >= self.config.demotion_threshold:
                new_level = max(TrustLevel.L0, TrustLevel(current_level - 1))
                if new_level < current_level:
                    self._demote(station, new_level, f"{consecutive_failures} consecutive failures")
                    result["demotion"] = new_level
                    result["current_level"] = new_level

        conn.close()
        return result

    def calculate_failure_rate(self, station: str, window_days: Optional[int] = None) -> float:
        """Calculate failure rate over time window."""
        window = window_days or self.config.window_days
        cutoff = (datetime.now() - timedelta(days=window)).isoformat()

        conn = self._get_conn()
        row = conn.execute("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN success = 0 THEN 1 ELSE 0 END) as failures
            FROM outcomes
            WHERE station = ? AND recorded_at > ?
        """, (station, cutoff)).fetchone()
        conn.close()

        if row and row["total"] > 0:
            return row["failures"] / row["total"]
        return 0.0

    def _get_task_count(self, station: str, window_days: Optional[int] = None) -> int:
        """Get total task count within window."""
        window = window_days or self.config.window_days
        cutoff = (datetime.now() - timedelta(days=window)).isoformat()

        conn = self._get_conn()
        row = conn.execute("""
            SELECT COUNT(*) as total
            FROM outcomes
            WHERE station = ? AND recorded_at > ?
        """, (station, cutoff)).fetchone()
        conn.close()

        return row["total"] if row else 0

    def _get_consecutive_failures(self, station: str) -> int:
        """Count consecutive recent failures."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT success FROM outcomes
            WHERE station = ?
            ORDER BY recorded_at DESC
            LIMIT 10
        """, (station,)).fetchall()
        conn.close()

        count = 0
        for row in rows:
            if row["success"] == 0:
                count += 1
            else:
                break
        return count

    def _check_promotion(self, station: str) -> Optional[TrustLevel]:
        """Check if station qualifies for promotion. Returns new level or None."""
        current_level = self.get_level(station)

        # Already at max
        if current_level >= TrustLevel.L3:
            return None

        # Check each higher level
        for level in [TrustLevel.L3, TrustLevel.L2, TrustLevel.L1]:
            if level <= current_level:
                continue

            level_config = self.config.levels.get(f"L{level.value}", {})
            max_failure_rate = level_config.get("max_failure_rate", 0.0)
            min_tasks = level_config.get("min_tasks", 0)

            failure_rate = self.calculate_failure_rate(station)
            task_count = self._get_task_count(station)

            if failure_rate <= max_failure_rate and task_count >= min_tasks:
                return level

        return None

    def check_promotion(self, station: str) -> Optional[TrustLevel]:
        """Public interface to check if station qualifies for promotion."""
        return self._check_promotion(station)

    def _promote(self, station: str, new_level: TrustLevel, reason: str) -> None:
        """Internal promotion with history recording."""
        conn = self._get_conn()
        old_level = self.get_level(station)

        # Update or insert level
        conn.execute("""
            INSERT INTO trust_levels (station, level, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(station) DO UPDATE SET
                level = excluded.level,
                updated_at = excluded.updated_at
        """, (station, new_level.value))

        # Record history
        conn.execute("""
            INSERT INTO trust_history (station, old_level, new_level, reason)
            VALUES (?, ?, ?, ?)
        """, (station, old_level.value, new_level.value, reason))

        conn.commit()
        conn.close()

    def promote(self, station: str, new_level: TrustLevel, reason: str) -> bool:
        """
        Promote station to new trust level.

        Returns True if promoted, False if already at or above target level.
        """
        current = self.get_level(station)
        if new_level <= current:
            return False

        self._promote(station, new_level, reason)
        return True

    def _demote(self, station: str, new_level: TrustLevel, reason: str) -> None:
        """Internal demotion with history recording."""
        conn = self._get_conn()
        old_level = self.get_level(station)

        # Update level
        conn.execute("""
            INSERT INTO trust_levels (station, level, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(station) DO UPDATE SET
                level = excluded.level,
                updated_at = excluded.updated_at
        """, (station, new_level.value))

        # Record history
        conn.execute("""
            INSERT INTO trust_history (station, old_level, new_level, reason)
            VALUES (?, ?, ?, ?)
        """, (station, old_level.value, new_level.value, reason))

        conn.commit()
        conn.close()

    def demote(self, station: str, new_level: TrustLevel, reason: str) -> bool:
        """
        Demote station to lower trust level.

        Returns True if demoted, False if already at or below target level.
        """
        current = self.get_level(station)
        if new_level >= current:
            return False

        self._demote(station, new_level, reason)
        return True

    def get_review_requirements(self, station: str) -> list[str]:
        """Get priority levels that require review for this station."""
        level = self.get_level(station)
        return self.config.review_requirements.get(f"L{level.value}", ["P0", "P1", "P2", "P3"])

    def needs_review(self, station: str, priority: str) -> bool:
        """Check if a task at given priority needs review for this station."""
        requirements = self.get_review_requirements(station)
        return priority in requirements

    def status(self) -> dict:
        """Return trust status for all stations."""
        # Get all stations from outcomes and trust_levels
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT DISTINCT station FROM (
                SELECT station FROM outcomes
                UNION
                SELECT station FROM trust_levels
            )
        """).fetchall()
        conn.close()

        result = {}
        for row in rows:
            station = row["station"]
            level = self.get_level(station)
            failure_rate = self.calculate_failure_rate(station)
            task_count = self._get_task_count(station)
            consecutive_failures = self._get_consecutive_failures(station)
            review_reqs = self.get_review_requirements(station)
            potential_promotion = self._check_promotion(station)

            result[station] = {
                "level": level.value,
                "level_name": str(level),
                "failure_rate": round(failure_rate, 4),
                "task_count": task_count,
                "consecutive_failures": consecutive_failures,
                "review_requirements": review_reqs,
                "potential_promotion": potential_promotion.value if potential_promotion else None,
            }

        return result

    def history(self, station: Optional[str] = None, limit: int = 50) -> list[dict]:
        """Return trust change history."""
        conn = self._get_conn()

        if station:
            rows = conn.execute("""
                SELECT * FROM trust_history
                WHERE station = ?
                ORDER BY changed_at DESC
                LIMIT ?
            """, (station, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM trust_history
                ORDER BY changed_at DESC
                LIMIT ?
            """, (limit,)).fetchall()

        conn.close()
        return [dict(row) for row in rows]

    def sync_from_plates(self) -> dict:
        """
        Sync trust data from plates/success and plates/failed directories.

        Returns summary of imported records.
        """
        imported = {"success": 0, "failed": 0, "skipped": 0}

        # Process success plates
        success_dir = FACTORY_ROOT / "plates" / "success"
        if success_dir.exists():
            for plate_file in success_dir.glob("*.json"):
                try:
                    data = json.loads(plate_file.read_text())
                    station = data.get("station")
                    ticket_id = data.get("ticket_id") or plate_file.stem

                    if station and not self._outcome_exists(station, ticket_id):
                        self._record_outcome_raw(station, True, ticket_id, data.get("completed_at"))
                        imported["success"] += 1
                    else:
                        imported["skipped"] += 1
                except (json.JSONDecodeError, KeyError):
                    imported["skipped"] += 1

        # Process failed plates
        failed_dir = FACTORY_ROOT / "plates" / "failed"
        if failed_dir.exists():
            for plate_file in failed_dir.glob("*.json"):
                try:
                    data = json.loads(plate_file.read_text())
                    station = data.get("station")
                    ticket_id = data.get("ticket_id") or plate_file.stem

                    if station and not self._outcome_exists(station, ticket_id):
                        self._record_outcome_raw(station, False, ticket_id, data.get("completed_at"))
                        imported["failed"] += 1
                    else:
                        imported["skipped"] += 1
                except (json.JSONDecodeError, KeyError):
                    imported["skipped"] += 1

        return imported

    def _outcome_exists(self, station: str, ticket_id: str) -> bool:
        """Check if an outcome already exists."""
        conn = self._get_conn()
        row = conn.execute("""
            SELECT 1 FROM outcomes
            WHERE station = ? AND ticket_id = ?
        """, (station, ticket_id)).fetchone()
        conn.close()
        return row is not None

    def _record_outcome_raw(
        self, station: str, success: bool, ticket_id: str, timestamp: Optional[str] = None
    ) -> None:
        """Record outcome without triggering promotion/demotion checks."""
        conn = self._get_conn()
        ts = timestamp or datetime.now().isoformat()
        conn.execute("""
            INSERT INTO outcomes (station, success, ticket_id, recorded_at)
            VALUES (?, ?, ?, ?)
        """, (station, 1 if success else 0, ticket_id, ts))
        conn.commit()
        conn.close()


# CLI
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Trust Ladder Management")
    subparsers = parser.add_subparsers(dest="command")

    # status command
    status_parser = subparsers.add_parser("status", help="Show trust status")
    status_parser.add_argument("--station", "-s", help="Specific station")
    status_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # history command
    history_parser = subparsers.add_parser("history", help="Show trust change history")
    history_parser.add_argument("--station", "-s", help="Specific station")
    history_parser.add_argument("--limit", "-l", type=int, default=20, help="Max records")
    history_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # record command
    record_parser = subparsers.add_parser("record", help="Record task outcome")
    record_parser.add_argument("--station", "-s", required=True, help="Station name")
    record_group = record_parser.add_mutually_exclusive_group(required=True)
    record_group.add_argument("--success", action="store_true", help="Record success")
    record_group.add_argument("--failure", action="store_true", help="Record failure")
    record_parser.add_argument("--ticket", "-t", help="Ticket ID")

    # sync command
    sync_parser = subparsers.add_parser("sync", help="Sync from plates directories")

    # promote command
    promote_parser = subparsers.add_parser("promote", help="Manually promote station")
    promote_parser.add_argument("--station", "-s", required=True, help="Station name")
    promote_parser.add_argument("--level", "-l", type=int, required=True, choices=[1, 2, 3],
                                help="Target level (1-3)")
    promote_parser.add_argument("--reason", "-r", default="Manual promotion", help="Reason")

    # demote command
    demote_parser = subparsers.add_parser("demote", help="Manually demote station")
    demote_parser.add_argument("--station", "-s", required=True, help="Station name")
    demote_parser.add_argument("--level", "-l", type=int, required=True, choices=[0, 1, 2],
                               help="Target level (0-2)")
    demote_parser.add_argument("--reason", "-r", default="Manual demotion", help="Reason")

    # review command
    review_parser = subparsers.add_parser("review", help="Check if task needs review")
    review_parser.add_argument("--station", "-s", required=True, help="Station name")
    review_parser.add_argument("--priority", "-p", required=True, choices=["P0", "P1", "P2", "P3"],
                               help="Task priority")

    args = parser.parse_args()
    tm = TrustManager()

    if args.command == "status":
        status = tm.status()

        if args.station:
            if args.station not in status:
                # If station not found, show default L0
                status = {args.station: {
                    "level": 0,
                    "level_name": str(TrustLevel.L0),
                    "failure_rate": 0.0,
                    "task_count": 0,
                    "consecutive_failures": 0,
                    "review_requirements": ["P0", "P1", "P2", "P3"],
                    "potential_promotion": None,
                }}
            else:
                status = {args.station: status[args.station]}

        if args.json:
            print(json.dumps(status, indent=2))
        else:
            if not status:
                print("No stations tracked yet.")
            else:
                for station, data in sorted(status.items()):
                    level = data["level"]
                    level_name = data["level_name"]

                    # Color level
                    if level == 0:
                        level_display = f"\033[33m{level_name}\033[0m"  # Yellow
                    elif level == 1:
                        level_display = f"\033[36m{level_name}\033[0m"  # Cyan
                    elif level == 2:
                        level_display = f"\033[32m{level_name}\033[0m"  # Green
                    else:
                        level_display = f"\033[35m{level_name}\033[0m"  # Magenta

                    failure_pct = data["failure_rate"] * 100
                    print(f"{station}: {level_display}")
                    print(f"  tasks: {data['task_count']}, "
                          f"failure rate: {failure_pct:.1f}%, "
                          f"reviews: {data['review_requirements']}")

                    if data.get("potential_promotion") is not None:
                        print(f"  \033[32m^ eligible for L{data['potential_promotion']}\033[0m")

                    if data["consecutive_failures"] > 0:
                        print(f"  \033[31m! {data['consecutive_failures']} consecutive failures\033[0m")

    elif args.command == "history":
        history = tm.history(args.station, args.limit)

        if args.json:
            print(json.dumps(history, indent=2))
        else:
            if not history:
                print("No trust changes recorded yet.")
            else:
                for entry in history:
                    old_level = TrustLevel(entry["old_level"])
                    new_level = TrustLevel(entry["new_level"])
                    direction = "promoted" if new_level > old_level else "demoted"

                    print(f"[{entry['changed_at']}] {entry['station']}: "
                          f"{old_level} -> {new_level} ({direction})")
                    if entry["reason"]:
                        print(f"  reason: {entry['reason']}")

    elif args.command == "record":
        success = args.success
        result = tm.record_outcome(args.station, success, args.ticket)

        status = "success" if success else "failure"
        print(f"Recorded {status} for {args.station}")
        print(f"  current level: {result['current_level']}")

        if result.get("promotion"):
            print(f"  \033[32mPROMOTED to {result['promotion']}\033[0m")
        elif result.get("demotion"):
            print(f"  \033[31mDEMOTED to {result['demotion']}\033[0m")

    elif args.command == "sync":
        result = tm.sync_from_plates()
        print(f"Synced from plates directories:")
        print(f"  successes: {result['success']}")
        print(f"  failures: {result['failed']}")
        print(f"  skipped (duplicates/errors): {result['skipped']}")

    elif args.command == "promote":
        new_level = TrustLevel(args.level)
        promoted = tm.promote(args.station, new_level, args.reason)

        if promoted:
            print(f"\033[32mPromoted {args.station} to {new_level}\033[0m")
            print(f"  reason: {args.reason}")
        else:
            current = tm.get_level(args.station)
            print(f"Cannot promote: {args.station} already at {current}")

    elif args.command == "demote":
        new_level = TrustLevel(args.level)
        demoted = tm.demote(args.station, new_level, args.reason)

        if demoted:
            print(f"\033[31mDemoted {args.station} to {new_level}\033[0m")
            print(f"  reason: {args.reason}")
        else:
            current = tm.get_level(args.station)
            print(f"Cannot demote: {args.station} already at {current}")

    elif args.command == "review":
        needs = tm.needs_review(args.station, args.priority)
        level = tm.get_level(args.station)

        if needs:
            print(f"\033[33mYES\033[0m - {args.priority} tasks require review at {level}")
        else:
            print(f"\033[32mNO\033[0m - {args.priority} tasks are auto-approved at {level}")

    else:
        parser.print_help()
