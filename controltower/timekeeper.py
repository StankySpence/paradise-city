#!/usr/bin/env python3
"""
TimeKeeper Daemon - Real-World Time Anchoring for Paradise City

The TimeKeeper:
1. Anchors all buildings to real-world time (timezone-aware)
2. Tracks task completion times to build estimation models
3. Provides time-to-completion estimates based on historical data
4. Broadcasts time synchronization events to Grid

Works in tandem with Radar daemon - Radar monitors for stuck work,
TimeKeeper ensures time tracking is accurate and provides estimates.

Usage:
    python -m controltower.timekeeper start           # Run in foreground
    python -m controltower.timekeeper start --daemon  # Run in background
    python -m controltower.timekeeper stop            # Stop daemon
    python -m controltower.timekeeper status          # Check status
    python -m controltower.timekeeper estimate <task_type>  # Get estimate
"""

import argparse
import json
import logging
import os
import signal
import sqlite3
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

# Configuration
TIMEKEEPER_ROOT = Path.home() / ".autonomous" / "paradise-city" / "controltower"
TIMEKEEPER_LOG = TIMEKEEPER_ROOT / "timekeeper.log"
TIMEKEEPER_PID = TIMEKEEPER_ROOT / "timekeeper.pid"
TIMEKEEPER_STATE = TIMEKEEPER_ROOT / "timekeeper_state.json"
TIMEKEEPER_DB = TIMEKEEPER_ROOT / "timekeeper.db"

SYNC_INTERVAL = 60  # 1 minute
MIN_SAMPLES_FOR_ESTIMATE = 3  # Minimum completed tasks to provide estimate


# Singleton
_timekeeper: Optional["TimeKeeper"] = None


def get_timekeeper() -> "TimeKeeper":
    """Get or create singleton timekeeper."""
    global _timekeeper
    if _timekeeper is None:
        _timekeeper = TimeKeeper()
    return _timekeeper


def reset_timekeeper() -> None:
    global _timekeeper
    _timekeeper = None


@dataclass
class TaskTiming:
    """Timing record for a completed task."""

    task_id: str
    task_type: str
    building: str
    started_at: datetime
    completed_at: datetime
    duration_seconds: float
    success: bool
    complexity: str = "medium"  # low, medium, high


@dataclass
class TimeEstimate:
    """Estimated time for a task type."""

    task_type: str
    estimated_seconds: float
    confidence: float  # 0-1
    sample_count: int
    min_seconds: float
    max_seconds: float
    std_dev: float

    @property
    def estimated_minutes(self) -> float:
        return self.estimated_seconds / 60

    @property
    def human_readable(self) -> str:
        """Return human-readable estimate."""
        mins = self.estimated_minutes
        if mins < 1:
            return f"~{int(self.estimated_seconds)} seconds"
        elif mins < 60:
            return f"~{int(mins)} minutes"
        else:
            hours = mins / 60
            return f"~{hours:.1f} hours"


@dataclass
class TimeAnchor:
    """Current time anchor broadcast to all buildings."""

    timestamp: datetime
    timezone_name: str
    utc_offset: str
    day_of_week: str
    is_business_hours: bool
    location: str


class TimeKeeperDB:
    """SQLite storage for task timing data."""

    def __init__(self, db_path: Path = TIMEKEEPER_DB):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS task_timings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT UNIQUE NOT NULL,
                    task_type TEXT NOT NULL,
                    building TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    success INTEGER NOT NULL,
                    complexity TEXT DEFAULT 'medium',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_task_type ON task_timings(task_type)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_building ON task_timings(building)
            """)

    def record_timing(self, timing: TaskTiming) -> bool:
        """Record a task timing."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO task_timings
                    (task_id, task_type, building, started_at, completed_at,
                     duration_seconds, success, complexity)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        timing.task_id,
                        timing.task_type,
                        timing.building,
                        timing.started_at.isoformat(),
                        timing.completed_at.isoformat(),
                        timing.duration_seconds,
                        1 if timing.success else 0,
                        timing.complexity,
                    ),
                )
            return True
        except Exception:
            return False

    def get_timings(
        self, task_type: str, success_only: bool = True, limit: int = 100
    ) -> list[TaskTiming]:
        """Get historical timings for a task type."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = """
                SELECT * FROM task_timings
                WHERE task_type = ?
            """
            if success_only:
                query += " AND success = 1"
            query += " ORDER BY completed_at DESC LIMIT ?"

            rows = conn.execute(query, (task_type, limit)).fetchall()
            return [
                TaskTiming(
                    task_id=row["task_id"],
                    task_type=row["task_type"],
                    building=row["building"],
                    started_at=datetime.fromisoformat(row["started_at"]),
                    completed_at=datetime.fromisoformat(row["completed_at"]),
                    duration_seconds=row["duration_seconds"],
                    success=bool(row["success"]),
                    complexity=row["complexity"] or "medium",
                )
                for row in rows
            ]

    def get_timings_by_building(
        self, task_type: str, building: str, success_only: bool = True, limit: int = 50
    ) -> list[TaskTiming]:
        """Get historical timings for a task type filtered by building."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = """
                SELECT * FROM task_timings
                WHERE task_type = ? AND building = ?
            """
            if success_only:
                query += " AND success = 1"
            query += " ORDER BY completed_at DESC LIMIT ?"

            rows = conn.execute(query, (task_type, building, limit)).fetchall()
            return [
                TaskTiming(
                    task_id=row["task_id"],
                    task_type=row["task_type"],
                    building=row["building"],
                    started_at=datetime.fromisoformat(row["started_at"]),
                    completed_at=datetime.fromisoformat(row["completed_at"]),
                    duration_seconds=row["duration_seconds"],
                    success=bool(row["success"]),
                    complexity=row["complexity"] or "medium",
                )
                for row in rows
            ]

    def get_all_task_types(self) -> list[str]:
        """Get all distinct task types."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("SELECT DISTINCT task_type FROM task_timings").fetchall()
            return [row[0] for row in rows]

    def get_stats(self) -> dict:
        """Get overall statistics."""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM task_timings").fetchone()[0]
            success = conn.execute(
                "SELECT COUNT(*) FROM task_timings WHERE success = 1"
            ).fetchone()[0]
            avg_duration = conn.execute(
                "SELECT AVG(duration_seconds) FROM task_timings WHERE success = 1"
            ).fetchone()[0]

            return {
                "total_tasks": total,
                "successful_tasks": success,
                "success_rate": success / total if total > 0 else 0,
                "avg_duration_seconds": avg_duration or 0,
            }


class TimeKeeper:
    """
    TimeKeeper - Anchors Paradise City to real-world time.

    Provides:
    - Time synchronization across all buildings
    - Task completion tracking
    - Time-to-completion estimates
    """

    # Arizona timezone (user's location)
    DEFAULT_TIMEZONE = "America/Phoenix"
    DEFAULT_LOCATION = "Arizona"

    def __init__(self, timezone_name: str = DEFAULT_TIMEZONE, location: str = DEFAULT_LOCATION):
        self.timezone_name = timezone_name
        self.location = location
        self.tz = ZoneInfo(timezone_name)
        self.db = TimeKeeperDB()
        self.logger = self._setup_logging()
        self._grid = None

    def _setup_logging(self) -> logging.Logger:
        """Set up logging."""
        TIMEKEEPER_ROOT.mkdir(parents=True, exist_ok=True)

        logger = logging.getLogger("timekeeper")
        logger.setLevel(logging.INFO)

        # File handler
        fh = logging.FileHandler(TIMEKEEPER_LOG)
        fh.setLevel(logging.INFO)
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(fh)

        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(logging.Formatter("[TIMEKEEPER] %(message)s"))
        logger.addHandler(ch)

        return logger

    def _get_grid(self):
        """Lazy load Grid for broadcasting."""
        if self._grid is None:
            try:
                from .grid import get_grid

                self._grid = get_grid(persist=True)
            except ImportError:
                self._grid = None
        return self._grid

    def now(self) -> datetime:
        """Get current time in configured timezone."""
        return datetime.now(self.tz)

    def get_anchor(self) -> TimeAnchor:
        """Get current time anchor."""
        now = self.now()
        utc_offset = now.strftime("%z")

        # Business hours: 9 AM - 6 PM on weekdays
        hour = now.hour
        is_weekday = now.weekday() < 5
        is_business_hours = is_weekday and 9 <= hour < 18

        return TimeAnchor(
            timestamp=now,
            timezone_name=self.timezone_name,
            utc_offset=f"UTC{utc_offset[:3]}:{utc_offset[3:]}",
            day_of_week=now.strftime("%A"),
            is_business_hours=is_business_hours,
            location=self.location,
        )

    def broadcast_anchor(self) -> None:
        """Broadcast time anchor to Grid."""
        grid = self._get_grid()
        if not grid:
            return

        anchor = self.get_anchor()
        try:
            grid.publish_sync(
                "timekeeper.anchor",
                {
                    "timestamp": anchor.timestamp.isoformat(),
                    "timezone": anchor.timezone_name,
                    "utc_offset": anchor.utc_offset,
                    "day_of_week": anchor.day_of_week,
                    "is_business_hours": anchor.is_business_hours,
                    "location": anchor.location,
                },
                "timekeeper",
            )
        except Exception as e:
            self.logger.debug(f"Could not broadcast anchor: {e}")

    def record_completion(
        self,
        task_id: str,
        task_type: str,
        building: str,
        started_at: datetime,
        completed_at: datetime,
        success: bool,
        complexity: str = "medium",
    ) -> bool:
        """Record a task completion for estimation."""
        duration = (completed_at - started_at).total_seconds()

        timing = TaskTiming(
            task_id=task_id,
            task_type=task_type,
            building=building,
            started_at=started_at,
            completed_at=completed_at,
            duration_seconds=duration,
            success=success,
            complexity=complexity,
        )

        result = self.db.record_timing(timing)
        if result:
            self.logger.info(
                f"Recorded: {task_type} completed in {duration:.1f}s (success={success})"
            )

            # Broadcast to Grid
            grid = self._get_grid()
            if grid:
                try:
                    grid.publish_sync(
                        "timekeeper.task_completed",
                        {
                            "task_id": task_id,
                            "task_type": task_type,
                            "building": building,
                            "duration_seconds": duration,
                            "success": success,
                        },
                        "timekeeper",
                    )
                except Exception:
                    pass

        return result

    def estimate(self, task_type: str) -> Optional[TimeEstimate]:
        """
        Get time estimate for a task type based on historical data.

        Returns None if insufficient data.
        """
        timings = self.db.get_timings(task_type, success_only=True, limit=50)

        if len(timings) < MIN_SAMPLES_FOR_ESTIMATE:
            return None

        durations = [t.duration_seconds for t in timings]

        # Calculate statistics
        avg = statistics.mean(durations)
        std = statistics.stdev(durations) if len(durations) > 1 else 0
        min_d = min(durations)
        max_d = max(durations)

        # Confidence based on sample size and variance
        # More samples + lower variance = higher confidence
        sample_factor = min(len(durations) / 20, 1.0)  # Max at 20 samples
        variance_factor = max(0, 1 - (std / avg)) if avg > 0 else 0
        confidence = (sample_factor * 0.6) + (variance_factor * 0.4)

        return TimeEstimate(
            task_type=task_type,
            estimated_seconds=avg,
            confidence=confidence,
            sample_count=len(durations),
            min_seconds=min_d,
            max_seconds=max_d,
            std_dev=std,
        )

    def estimate_duration(self, task_type: str, building: str = None) -> Optional[TimeEstimate]:
        """
        Enhanced estimate that can filter by building.

        If building is provided, only uses timings from that building.
        Falls back to all-building estimate if building-specific data is insufficient.
        """
        if building:
            # Try building-specific estimate
            building_timings = self.db.get_timings_by_building(
                task_type, building, success_only=True, limit=50
            )

            if len(building_timings) >= MIN_SAMPLES_FOR_ESTIMATE:
                durations = [t.duration_seconds for t in building_timings]

                avg = statistics.mean(durations)
                std = statistics.stdev(durations) if len(durations) > 1 else 0
                min_d = min(durations)
                max_d = max(durations)

                sample_factor = min(len(durations) / 20, 1.0)
                variance_factor = max(0, 1 - (std / avg)) if avg > 0 else 0
                confidence = (sample_factor * 0.6) + (variance_factor * 0.4)

                return TimeEstimate(
                    task_type=task_type,
                    estimated_seconds=avg,
                    confidence=confidence,
                    sample_count=len(durations),
                    min_seconds=min_d,
                    max_seconds=max_d,
                    std_dev=std,
                )

        # Fallback to all-building estimate
        return self.estimate(task_type)

    def get_all_estimates(self) -> dict[str, TimeEstimate]:
        """Get estimates for all known task types."""
        estimates = {}
        for task_type in self.db.get_all_task_types():
            est = self.estimate(task_type)
            if est:
                estimates[task_type] = est
        return estimates

    def get_overdue_tasks(self, threshold_multiplier: float = 2.0) -> list[dict]:
        """
        Check factory tickets for overdue tasks.

        For each in-progress task:
        - Estimate expected duration using estimate()
        - If actual elapsed > threshold_multiplier * estimate, flag as overdue

        Returns list of dicts:
        [{"task_id": str, "task_type": str, "elapsed_seconds": float,
          "estimated_seconds": float, "overdue_factor": float}]
        """
        tickets_dir = Path.home() / ".autonomous" / "factory" / "tickets"
        if not tickets_dir.exists():
            return []

        overdue = []
        now = self.now()

        for ticket_file in tickets_dir.glob("*.json"):
            try:
                ticket_data = json.loads(ticket_file.read_text())
                status = ticket_data.get("status", "")

                # Only check in-progress tasks
                if status != "in_progress":
                    continue

                task_id = ticket_data.get("id", "")
                task_type = ticket_data.get("task_type", "")
                created_at_str = ticket_data.get("created_at", "")

                if not task_type or not created_at_str:
                    continue

                # Calculate elapsed time
                created_at = datetime.fromisoformat(created_at_str)
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=self.tz)
                elapsed_seconds = (now - created_at).total_seconds()

                # Get estimate for this task type
                estimate = self.estimate(task_type)
                if not estimate:
                    # No estimate available, can't determine if overdue
                    continue

                estimated_seconds = estimate.estimated_seconds
                threshold = estimated_seconds * threshold_multiplier

                # Check if overdue
                if elapsed_seconds > threshold:
                    overdue_factor = elapsed_seconds / estimated_seconds
                    overdue.append(
                        {
                            "task_id": task_id,
                            "task_type": task_type,
                            "elapsed_seconds": elapsed_seconds,
                            "estimated_seconds": estimated_seconds,
                            "overdue_factor": overdue_factor,
                        }
                    )

            except Exception as e:
                self.logger.debug(f"Error checking ticket {ticket_file.name}: {e}")
                continue

        return overdue

    def get_efficiency_report(self, building: str = None) -> dict:
        """
        Get efficiency report for a building or all buildings.

        Returns:
        {
            "building": building or "all",
            "total_tasks": int,
            "avg_duration": float,
            "success_rate": float,
            "fastest_task": {"task_type": str, "duration": float},
            "slowest_task": {"task_type": str, "duration": float},
            "tasks_by_complexity": {"low": int, "medium": int, "high": int},
        }
        """
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row

            # Build query
            if building:
                where_clause = "WHERE building = ?"
                params = [building]
            else:
                where_clause = ""
                params = []

            # Total tasks
            query = f"SELECT COUNT(*) FROM task_timings {where_clause}"
            total_tasks = conn.execute(query, params).fetchone()[0]

            if total_tasks == 0:
                return {
                    "building": building or "all",
                    "total_tasks": 0,
                    "avg_duration": 0.0,
                    "success_rate": 0.0,
                    "fastest_task": None,
                    "slowest_task": None,
                    "tasks_by_complexity": {"low": 0, "medium": 0, "high": 0},
                }

            # Average duration (successful tasks only)
            query = f"""
                SELECT AVG(duration_seconds)
                FROM task_timings
                {where_clause}
                {"AND success = 1" if where_clause else "WHERE success = 1"}
            """
            avg_duration = conn.execute(query, params).fetchone()[0] or 0.0

            # Success rate
            query = f"""
                SELECT COUNT(*) FROM task_timings
                {where_clause}
                {"AND success = 1" if where_clause else "WHERE success = 1"}
            """
            successful_tasks = conn.execute(query, params).fetchone()[0]
            success_rate = successful_tasks / total_tasks if total_tasks > 0 else 0.0

            # Fastest task (by average duration for each task type)
            query = f"""
                SELECT task_type, AVG(duration_seconds) as avg_duration
                FROM task_timings
                {where_clause}
                {"AND success = 1" if where_clause else "WHERE success = 1"}
                GROUP BY task_type
                ORDER BY avg_duration ASC
                LIMIT 1
            """
            fastest_row = conn.execute(query, params).fetchone()
            fastest_task = None
            if fastest_row:
                fastest_task = {
                    "task_type": fastest_row["task_type"],
                    "duration": fastest_row["avg_duration"],
                }

            # Slowest task (by average duration for each task type)
            query = f"""
                SELECT task_type, AVG(duration_seconds) as avg_duration
                FROM task_timings
                {where_clause}
                {"AND success = 1" if where_clause else "WHERE success = 1"}
                GROUP BY task_type
                ORDER BY avg_duration DESC
                LIMIT 1
            """
            slowest_row = conn.execute(query, params).fetchone()
            slowest_task = None
            if slowest_row:
                slowest_task = {
                    "task_type": slowest_row["task_type"],
                    "duration": slowest_row["avg_duration"],
                }

            # Tasks by complexity
            query = f"""
                SELECT complexity, COUNT(*) as count
                FROM task_timings
                {where_clause}
                GROUP BY complexity
            """
            complexity_rows = conn.execute(query, params).fetchall()
            tasks_by_complexity = {"low": 0, "medium": 0, "high": 0}
            for row in complexity_rows:
                comp = row["complexity"] or "medium"
                if comp in tasks_by_complexity:
                    tasks_by_complexity[comp] = row["count"]

            return {
                "building": building or "all",
                "total_tasks": total_tasks,
                "avg_duration": avg_duration,
                "success_rate": success_rate,
                "fastest_task": fastest_task,
                "slowest_task": slowest_task,
                "tasks_by_complexity": tasks_by_complexity,
            }

    def sync_from_feedback(self) -> int:
        """
        Import task timings from Feedback database.

        This allows TimeKeeper to use existing completion data.
        """
        feedback_db = TIMEKEEPER_ROOT / "feedback.db"
        if not feedback_db.exists():
            return 0

        count = 0
        try:
            with sqlite3.connect(feedback_db) as conn:
                conn.row_factory = sqlite3.Row
                # Get outcomes with duration data
                rows = conn.execute("""
                    SELECT task_id, task_type, building, duration_seconds, success, timestamp
                    FROM outcomes
                    WHERE duration_seconds > 0
                    ORDER BY timestamp DESC
                    LIMIT 500
                """).fetchall()

                for row in rows:
                    # Reconstruct timing (we don't have started_at, so estimate it)
                    completed_at = datetime.fromisoformat(row["timestamp"])
                    started_at = completed_at - timedelta(seconds=row["duration_seconds"])

                    timing = TaskTiming(
                        task_id=row["task_id"],
                        task_type=row["task_type"],
                        building=row["building"],
                        started_at=started_at,
                        completed_at=completed_at,
                        duration_seconds=row["duration_seconds"],
                        success=bool(row["success"]),
                    )

                    if self.db.record_timing(timing):
                        count += 1

        except Exception as e:
            self.logger.error(f"Error syncing from feedback: {e}")

        if count > 0:
            self.logger.info(f"Imported {count} timings from feedback database")

        return count

    def get_stats(self) -> dict:
        """Get TimeKeeper statistics."""
        anchor = self.get_anchor()
        db_stats = self.db.get_stats()
        estimates = self.get_all_estimates()

        return {
            "current_time": anchor.timestamp.isoformat(),
            "timezone": anchor.timezone_name,
            "location": anchor.location,
            "is_business_hours": anchor.is_business_hours,
            "task_stats": db_stats,
            "estimate_count": len(estimates),
            "task_types_tracked": list(estimates.keys()),
        }


class TimeKeeperDaemon:
    """Daemon that runs TimeKeeper synchronization."""

    def __init__(self):
        self.timekeeper = TimeKeeper()
        self.running = False
        self.sync_count = 0

    def start(self, daemon: bool = False, test_mode: bool = False):
        """Start the TimeKeeper daemon."""
        if daemon:
            self._daemonize()

        self.running = True
        self.timekeeper.logger.info(f"TimeKeeper daemon starting (PID: {os.getpid()})")
        self.timekeeper.logger.info(f"Timezone: {self.timekeeper.timezone_name}")
        self.timekeeper.logger.info(f"Location: {self.timekeeper.location}")

        # Write PID file
        TIMEKEEPER_PID.parent.mkdir(parents=True, exist_ok=True)
        TIMEKEEPER_PID.write_text(str(os.getpid()))

        # Set up signal handlers
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

        # Initial sync from feedback
        self.timekeeper.sync_from_feedback()

        try:
            while self.running:
                self._tick()

                if test_mode and self.sync_count >= 5:
                    self.timekeeper.logger.info("Test mode complete")
                    break

                time.sleep(SYNC_INTERVAL)
        finally:
            self._cleanup()

    def _tick(self):
        """Perform one sync cycle."""
        self.sync_count += 1
        try:
            # Broadcast time anchor
            self.timekeeper.broadcast_anchor()

            # Log current state
            anchor = self.timekeeper.get_anchor()
            self.timekeeper.logger.info(
                f"Sync #{self.sync_count}: {anchor.timestamp.strftime('%Y-%m-%d %H:%M:%S %Z')} "
                f"({'business hours' if anchor.is_business_hours else 'off hours'})"
            )

            # Save state
            self._save_state()

        except Exception as e:
            self.timekeeper.logger.error(f"Sync error: {e}")

    def _save_state(self):
        """Save daemon state."""
        try:
            state = {
                "running": True,
                "pid": os.getpid(),
                "sync_count": self.sync_count,
                "last_sync": datetime.now().isoformat(),
                "stats": self.timekeeper.get_stats(),
            }
            TIMEKEEPER_STATE.write_text(json.dumps(state, indent=2, default=str))
        except Exception as e:
            self.timekeeper.logger.error(f"Error saving state: {e}")

    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signal."""
        self.timekeeper.logger.info("Shutdown signal received")
        self.running = False

    def _cleanup(self):
        """Clean up on exit."""
        if TIMEKEEPER_PID.exists():
            TIMEKEEPER_PID.unlink()

        # Update state
        try:
            state = {
                "running": False,
                "stopped_at": datetime.now().isoformat(),
                "sync_count": self.sync_count,
            }
            TIMEKEEPER_STATE.write_text(json.dumps(state, indent=2))
        except Exception:
            pass

        self.timekeeper.logger.info("TimeKeeper daemon stopped")

    def _daemonize(self):
        """Fork into background daemon."""
        if os.fork() > 0:
            sys.exit(0)

        os.setsid()

        if os.fork() > 0:
            sys.exit(0)

        sys.stdout.flush()
        sys.stderr.flush()
        with open("/dev/null", "r") as devnull:
            os.dup2(devnull.fileno(), sys.stdin.fileno())
        with open(TIMEKEEPER_LOG, "a") as log:
            os.dup2(log.fileno(), sys.stdout.fileno())
            os.dup2(log.fileno(), sys.stderr.fileno())


def get_status() -> dict:
    """Get TimeKeeper status."""
    result = {
        "running": False,
        "pid": None,
        "last_sync": None,
        "stats": None,
    }

    if TIMEKEEPER_PID.exists():
        try:
            pid = int(TIMEKEEPER_PID.read_text().strip())
            os.kill(pid, 0)
            result["running"] = True
            result["pid"] = pid
        except (ValueError, ProcessLookupError, PermissionError):
            pass

    if TIMEKEEPER_STATE.exists():
        try:
            state = json.loads(TIMEKEEPER_STATE.read_text())
            result["last_sync"] = state.get("last_sync")
            result["stats"] = state.get("stats")
            result["sync_count"] = state.get("sync_count")
        except Exception:
            pass

    return result


def stop_daemon():
    """Stop the TimeKeeper daemon."""
    if not TIMEKEEPER_PID.exists():
        print("TimeKeeper daemon not running")
        return False

    try:
        pid = int(TIMEKEEPER_PID.read_text().strip())
        os.kill(pid, signal.SIGTERM)
        print(f"Sent SIGTERM to PID {pid}")

        for _ in range(10):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                print("TimeKeeper daemon stopped")
                return True

        os.kill(pid, signal.SIGKILL)
        return True
    except Exception as e:
        print(f"Error stopping daemon: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="TimeKeeper Daemon")
    parser.add_argument(
        "command",
        choices=["start", "stop", "status", "estimate", "sync"],
        help="Command to execute",
    )
    parser.add_argument(
        "--daemon",
        "-d",
        action="store_true",
        help="Run in background",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run for 5 cycles then exit",
    )
    parser.add_argument(
        "task_type",
        nargs="?",
        help="Task type for estimate command",
    )

    args = parser.parse_args()

    if args.command == "start":
        daemon = TimeKeeperDaemon()
        daemon.start(daemon=args.daemon, test_mode=args.test_mode)

    elif args.command == "stop":
        stop_daemon()

    elif args.command == "status":
        status = get_status()
        print("TimeKeeper Status")
        print("=" * 40)
        print(f"Running: {status['running']}")
        if status["pid"]:
            print(f"PID: {status['pid']}")
        if status["last_sync"]:
            print(f"Last sync: {status['last_sync']}")
        if status.get("sync_count"):
            print(f"Sync count: {status['sync_count']}")
        if status["stats"]:
            s = status["stats"]
            print(f"\nCurrent time: {s.get('current_time', 'unknown')}")
            print(f"Timezone: {s.get('timezone', 'unknown')}")
            print(f"Location: {s.get('location', 'unknown')}")
            print(f"Business hours: {s.get('is_business_hours', False)}")
            ts = s.get("task_stats", {})
            print(f"\nTasks tracked: {ts.get('total_tasks', 0)}")
            print(f"Success rate: {ts.get('success_rate', 0):.1%}")
            print(f"Avg duration: {ts.get('avg_duration_seconds', 0):.1f}s")
            print(f"Task types: {len(s.get('task_types_tracked', []))}")

    elif args.command == "estimate":
        if not args.task_type:
            # Show all estimates
            tk = TimeKeeper()
            estimates = tk.get_all_estimates()
            if not estimates:
                print("No estimates available (insufficient data)")
            else:
                print("Task Type Estimates")
                print("=" * 60)
                for task_type, est in sorted(estimates.items()):
                    print(f"\n{task_type}:")
                    print(f"  Estimate: {est.human_readable}")
                    print(f"  Confidence: {est.confidence:.0%}")
                    print(f"  Samples: {est.sample_count}")
                    print(f"  Range: {est.min_seconds:.1f}s - {est.max_seconds:.1f}s")
        else:
            tk = TimeKeeper()
            est = tk.estimate(args.task_type)
            if est:
                print(f"Estimate for '{args.task_type}':")
                print(f"  {est.human_readable}")
                print(f"  Confidence: {est.confidence:.0%}")
                print(f"  Based on {est.sample_count} samples")
            else:
                print(f"No estimate available for '{args.task_type}'")
                print("(Need at least 3 completed tasks)")

    elif args.command == "sync":
        tk = TimeKeeper()
        count = tk.sync_from_feedback()
        print(f"Synced {count} timings from feedback database")


if __name__ == "__main__":
    main()
