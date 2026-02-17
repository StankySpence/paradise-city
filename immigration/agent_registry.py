"""Agent registry for persistent identity."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


@dataclass
class AgentProfile:
    """Persistent agent profile."""

    agent_id: str
    building: str
    created_at: datetime
    tasks_completed: int = 0
    tasks_failed: int = 0
    trust_level: int = 0
    specializations: list[str] = field(default_factory=list)
    last_active: Optional[datetime] = None

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        total = self.tasks_completed + self.tasks_failed
        return self.tasks_completed / total if total > 0 else 0.0


class AgentRegistry:
    """
    Persistent agent identity registry.

    Tracks agent profiles, success rates, and specializations across sessions.
    """

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = (
            db_path or Path.home() / ".autonomous" / "paradise-city" / "immigration" / "agents.db"
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS agents (
                    agent_id TEXT PRIMARY KEY,
                    building TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    tasks_completed INTEGER DEFAULT 0,
                    tasks_failed INTEGER DEFAULT 0,
                    trust_level INTEGER DEFAULT 0,
                    specializations TEXT DEFAULT '[]',
                    last_active TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_agents_building ON agents(building);
                CREATE INDEX IF NOT EXISTS idx_agents_trust ON agents(trust_level);
            """)

        # Set secure permissions
        try:
            from core.security import secure_db_permissions

            secure_db_permissions(self.db_path)
        except ImportError:
            import os

            os.chmod(self.db_path, 0o600)

    def register(self, building: str) -> str:
        """
        Register a new agent and return its ID.

        Args:
            building: Building the agent belongs to

        Returns:
            Generated agent ID (format: building-uuid6-NNNNNN)
        """
        now = datetime.now()
        short_uuid = uuid.uuid4().hex[:6]
        sequence = now.strftime("%H%M%S")
        agent_id = f"{building}-{short_uuid}-{sequence}"

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO agents (agent_id, building, created_at, last_active)
                VALUES (?, ?, ?, ?)
            """,
                (agent_id, building, now.isoformat(), now.isoformat()),
            )

        return agent_id

    def get(self, agent_id: str) -> Optional[AgentProfile]:
        """Get agent profile by ID."""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM agents WHERE agent_id = ?", (agent_id,)).fetchone()

        if not row:
            return None

        import json

        return AgentProfile(
            agent_id=row[0],
            building=row[1],
            created_at=datetime.fromisoformat(row[2]),
            tasks_completed=row[3],
            tasks_failed=row[4],
            trust_level=row[5],
            specializations=json.loads(row[6]) if row[6] else [],
            last_active=datetime.fromisoformat(row[7]) if row[7] else None,
        )

    def record_completion(self, agent_id: str, success: bool) -> None:
        """Record task completion for an agent."""
        now = datetime.now().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            if success:
                conn.execute(
                    """
                    UPDATE agents
                    SET tasks_completed = tasks_completed + 1, last_active = ?
                    WHERE agent_id = ?
                """,
                    (now, agent_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE agents
                    SET tasks_failed = tasks_failed + 1, last_active = ?
                    WHERE agent_id = ?
                """,
                    (now, agent_id),
                )

    def add_specialization(self, agent_id: str, specialization: str) -> None:
        """Add a specialization to an agent."""
        import json

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT specializations FROM agents WHERE agent_id = ?", (agent_id,)
            ).fetchone()

            if row:
                specs = json.loads(row[0]) if row[0] else []
                if specialization not in specs:
                    specs.append(specialization)
                    conn.execute(
                        "UPDATE agents SET specializations = ? WHERE agent_id = ?",
                        (json.dumps(specs), agent_id),
                    )

    def get_by_building(self, building: str, limit: int = 10) -> list[AgentProfile]:
        """Get agents for a building, ordered by success rate."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM agents
                WHERE building = ?
                ORDER BY (CAST(tasks_completed AS REAL) / NULLIF(tasks_completed + tasks_failed, 0)) DESC
                LIMIT ?
            """,
                (building, limit),
            ).fetchall()

        import json

        return [
            AgentProfile(
                agent_id=row[0],
                building=row[1],
                created_at=datetime.fromisoformat(row[2]),
                tasks_completed=row[3],
                tasks_failed=row[4],
                trust_level=row[5],
                specializations=json.loads(row[6]) if row[6] else [],
                last_active=datetime.fromisoformat(row[7]) if row[7] else None,
            )
            for row in rows
        ]

    def update_trust_level(self, agent_id: str, trust_level: int) -> None:
        """Update agent trust level (0-3)."""
        if trust_level < 0 or trust_level > 3:
            raise ValueError(f"Trust level must be 0-3, got {trust_level}")

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE agents SET trust_level = ? WHERE agent_id = ?", (trust_level, agent_id)
            )

    def cleanup_stale(self, max_age_hours: int = 24) -> int:
        """
        Remove agent records older than max_age_hours.

        Args:
            max_age_hours: Maximum age in hours before an agent is considered stale

        Returns:
            Count of removed records
        """
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        cutoff_iso = cutoff.isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM agents WHERE created_at < ?", (cutoff_iso,))
            return cursor.rowcount

    def get_agent_stats(self, building: Optional[str] = None) -> dict:
        """
        Get agent statistics per building or overall.

        Args:
            building: Optional building name to filter by. If None, returns overall stats.

        Returns:
            Dictionary with spawn_count, success_rate, avg_duration_seconds
        """

        with sqlite3.connect(self.db_path) as conn:
            if building:
                row = conn.execute(
                    """
                    SELECT
                        COUNT(*) as spawn_count,
                        SUM(tasks_completed) as total_completed,
                        SUM(tasks_failed) as total_failed,
                        AVG(
                            CASE
                                WHEN last_active IS NOT NULL AND created_at IS NOT NULL
                                THEN (julianday(last_active) - julianday(created_at)) * 86400
                                ELSE NULL
                            END
                        ) as avg_duration
                    FROM agents
                    WHERE building = ?
                """,
                    (building,),
                ).fetchone()
            else:
                row = conn.execute("""
                    SELECT
                        COUNT(*) as spawn_count,
                        SUM(tasks_completed) as total_completed,
                        SUM(tasks_failed) as total_failed,
                        AVG(
                            CASE
                                WHEN last_active IS NOT NULL AND created_at IS NOT NULL
                                THEN (julianday(last_active) - julianday(created_at)) * 86400
                                ELSE NULL
                            END
                        ) as avg_duration
                    FROM agents
                """).fetchone()

        spawn_count = row[0] if row else 0
        total_completed = row[1] if row and row[1] else 0
        total_failed = row[2] if row and row[2] else 0
        avg_duration = row[3] if row and row[3] else 0.0

        total_tasks = total_completed + total_failed
        success_rate = total_completed / total_tasks if total_tasks > 0 else 0.0

        return {
            "spawn_count": spawn_count,
            "success_rate": success_rate,
            "avg_duration_seconds": avg_duration,
        }

    def find_agent(self, agent_id: str) -> Optional[dict]:
        """
        Find and return agent record as dictionary.

        Args:
            agent_id: Agent ID to look up

        Returns:
            Agent record as dict, or None if not found
        """
        import json

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM agents WHERE agent_id = ?", (agent_id,)).fetchone()

        if not row:
            return None

        return {
            "agent_id": row[0],
            "building": row[1],
            "created_at": row[2],
            "tasks_completed": row[3],
            "tasks_failed": row[4],
            "trust_level": row[5],
            "specializations": json.loads(row[6]) if row[6] else [],
            "last_active": row[7] if row[7] else None,
        }
