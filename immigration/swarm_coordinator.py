"""Swarm coordinator for multi-agent parallel execution."""
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
from threading import Lock
import json
import sqlite3

@dataclass
class ResourceLock:
    """A resource lock for file-level coordination."""
    resource: str
    agent_id: str
    acquired_at: datetime
    expires_at: Optional[datetime] = None

@dataclass
class AgentMessage:
    """Message between swarm agents."""
    from_agent: str
    to_agent: str
    message_type: str  # "dependency_complete", "resource_released", "error"
    content: str
    timestamp: datetime

class SwarmCoordinator:
    """
    Coordinate swarm execution with resource locking and messaging.

    Prevents file conflicts by tracking which agent owns which files.
    """

    def __init__(self, swarm_id: str, db_path: Optional[Path] = None):
        self.swarm_id = swarm_id
        self.db_path = db_path or Path.home() / ".autonomous" / "paradise-city" / "immigration" / "swarm_state.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS locks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    swarm_id TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at TEXT,
                    released INTEGER DEFAULT 0,
                    UNIQUE(swarm_id, resource, released)
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    swarm_id TEXT NOT NULL,
                    from_agent TEXT NOT NULL,
                    to_agent TEXT NOT NULL,
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    read INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS dependencies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    swarm_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    depends_on TEXT NOT NULL,
                    satisfied INTEGER DEFAULT 0
                );

                CREATE INDEX IF NOT EXISTS idx_locks_swarm ON locks(swarm_id);
                CREATE INDEX IF NOT EXISTS idx_messages_to ON messages(to_agent, read);
            """)

        # Set secure permissions
        try:
            from core.security import secure_db_permissions
            secure_db_permissions(self.db_path)
        except ImportError:
            import os
            os.chmod(self.db_path, 0o600)

    def acquire_lock(self, resource: str, agent_id: str, timeout_seconds: int = 300) -> bool:
        """
        Try to acquire a lock on a resource.

        Args:
            resource: Resource path (e.g., "factory/spawner.py")
            agent_id: Agent requesting the lock
            timeout_seconds: Lock expiration time

        Returns:
            True if lock acquired, False if resource is locked by another agent
        """
        now = datetime.now()
        expires = datetime.fromtimestamp(now.timestamp() + timeout_seconds)

        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                # Check for existing active lock
                existing = conn.execute("""
                    SELECT agent_id, expires_at FROM locks
                    WHERE swarm_id = ? AND resource = ? AND released = 0
                """, (self.swarm_id, resource)).fetchone()

                if existing:
                    existing_agent, expires_str = existing
                    if existing_agent == agent_id:
                        # Already own it
                        return True

                    # Check if expired
                    if expires_str:
                        expires_time = datetime.fromisoformat(expires_str)
                        if now > expires_time:
                            # Expired, take over
                            conn.execute("""
                                UPDATE locks SET released = 1
                                WHERE swarm_id = ? AND resource = ? AND released = 0
                            """, (self.swarm_id, resource))
                        else:
                            return False  # Still locked
                    else:
                        return False  # No expiration, still locked

                # Acquire lock
                conn.execute("""
                    INSERT INTO locks (swarm_id, resource, agent_id, acquired_at, expires_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (self.swarm_id, resource, agent_id, now.isoformat(), expires.isoformat()))

                return True

    def release_lock(self, resource: str, agent_id: str) -> None:
        """Release a lock on a resource."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE locks SET released = 1
                WHERE swarm_id = ? AND resource = ? AND agent_id = ? AND released = 0
            """, (self.swarm_id, resource, agent_id))

    def send_message(
        self,
        from_agent: str,
        to_agent: str,
        message_type: str,
        content: str
    ) -> None:
        """Send a message to another agent."""
        now = datetime.now()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO messages (swarm_id, from_agent, to_agent, message_type, content, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (self.swarm_id, from_agent, to_agent, message_type, content, now.isoformat()))

    def get_messages(self, agent_id: str, mark_read: bool = True) -> list[AgentMessage]:
        """Get unread messages for an agent."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT id, from_agent, to_agent, message_type, content, timestamp
                FROM messages
                WHERE swarm_id = ? AND to_agent = ? AND read = 0
                ORDER BY timestamp
            """, (self.swarm_id, agent_id)).fetchall()

            if mark_read and rows:
                ids = [row[0] for row in rows]
                conn.execute(
                    f"UPDATE messages SET read = 1 WHERE id IN ({','.join('?' * len(ids))})",
                    ids
                )

        return [
            AgentMessage(
                from_agent=row[1],
                to_agent=row[2],
                message_type=row[3],
                content=row[4],
                timestamp=datetime.fromisoformat(row[5]),
            )
            for row in rows
        ]

    def broadcast(self, from_agent: str, message_type: str, content: str) -> None:
        """Broadcast a message to all agents in the swarm."""
        now = datetime.now()

        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO messages (swarm_id, from_agent, to_agent, message_type, content, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (self.swarm_id, from_agent, "*", message_type, content, now.isoformat()))

    def register_dependency(self, task_id: str, depends_on: str) -> None:
        """Register that task_id depends on depends_on."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR IGNORE INTO dependencies (swarm_id, task_id, depends_on)
                VALUES (?, ?, ?)
            """, (self.swarm_id, task_id, depends_on))

    def mark_complete(self, task_id: str) -> None:
        """Mark a task as complete, satisfying dependencies."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                UPDATE dependencies SET satisfied = 1
                WHERE swarm_id = ? AND depends_on = ?
            """, (self.swarm_id, task_id))

    def can_start(self, task_id: str) -> bool:
        """Check if all dependencies for a task are satisfied."""
        with sqlite3.connect(self.db_path) as conn:
            unsatisfied = conn.execute("""
                SELECT COUNT(*) FROM dependencies
                WHERE swarm_id = ? AND task_id = ? AND satisfied = 0
            """, (self.swarm_id, task_id)).fetchone()[0]

        return unsatisfied == 0

    def get_locked_resources(self) -> list[ResourceLock]:
        """Get all currently locked resources."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT resource, agent_id, acquired_at, expires_at
                FROM locks
                WHERE swarm_id = ? AND released = 0
            """, (self.swarm_id,)).fetchall()

        return [
            ResourceLock(
                resource=row[0],
                agent_id=row[1],
                acquired_at=datetime.fromisoformat(row[2]),
                expires_at=datetime.fromisoformat(row[3]) if row[3] else None,
            )
            for row in rows
        ]

    def cleanup(self) -> None:
        """Clean up all state for this swarm."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM locks WHERE swarm_id = ?", (self.swarm_id,))
            conn.execute("DELETE FROM messages WHERE swarm_id = ?", (self.swarm_id,))
            conn.execute("DELETE FROM dependencies WHERE swarm_id = ?", (self.swarm_id,))
