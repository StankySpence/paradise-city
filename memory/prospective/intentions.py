"""
Intentions Management - Paradise City Memory v2

Prospective memory: intentions to do things in the future with various triggers.

Usage:
    from memory.prospective.intentions import Intentions, IntentionStatus

    i = Intentions()
    id = i.set("Refactor auth module", due="2026-01-30")
    print(i.get(id))
    i.complete(id)
"""

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import List, Optional, Union

from memory.config import ensure_data_dir


class IntentionStatus(str, Enum):
    """Lifecycle states for intentions."""

    PENDING = "pending"
    COMPLETED = "completed"
    SNOOZED = "snoozed"
    CANCELLED = "cancelled"


@dataclass
class Intention:
    """
    A prospective memory: something to remember to do.

    Attributes:
        id: Unique identifier
        content: What to do
        created_at: When the intention was set
        due_date: Optional specific date/time trigger
        due_context: Optional context trigger (JSON dict)
        due_event: Optional event trigger (e.g., "build_success")
        status: Current lifecycle state
        snooze_until: If snoozed, when to resurface
        related_memory_id: Optional link to a retrospective memory
    """

    id: str
    content: str
    created_at: datetime
    status: IntentionStatus = IntentionStatus.PENDING
    due_date: Optional[datetime] = None
    due_context: Optional[dict] = None
    due_event: Optional[str] = None
    snooze_until: Optional[datetime] = None
    related_memory_id: Optional[str] = None

    def is_time_triggered(self) -> bool:
        """Check if this intention has a time trigger."""
        return self.due_date is not None

    def is_context_triggered(self) -> bool:
        """Check if this intention has a context trigger."""
        return self.due_context is not None

    def is_event_triggered(self) -> bool:
        """Check if this intention has an event trigger."""
        return self.due_event is not None

    def is_due_by_time(self, now: Optional[datetime] = None) -> bool:
        """Check if this intention is due based on time."""
        if not self.is_time_triggered():
            return False
        if self.status != IntentionStatus.PENDING:
            return False
        if self.snooze_until and (now or datetime.now()) < self.snooze_until:
            return False
        return (now or datetime.now()) >= self.due_date

    def matches_context(self, context: dict) -> bool:
        """Check if this intention matches the given context."""
        if not self.is_context_triggered():
            return False
        if self.status != IntentionStatus.PENDING:
            return False
        # All keys in due_context must match context
        for key, value in self.due_context.items():
            if key not in context or context[key] != value:
                return False
        return True

    def matches_event(self, event: str) -> bool:
        """Check if this intention matches the given event."""
        if not self.is_event_triggered():
            return False
        if self.status != IntentionStatus.PENDING:
            return False
        return self.due_event == event

    def to_dict(self) -> dict:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "due_context": json.dumps(self.due_context) if self.due_context else None,
            "due_event": self.due_event,
            "status": self.status.value,
            "snooze_until": self.snooze_until.isoformat() if self.snooze_until else None,
            "related_memory_id": self.related_memory_id,
        }

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Intention":
        """Create from database row."""
        return cls(
            id=row["id"],
            content=row["content"],
            created_at=datetime.fromisoformat(row["created_at"]),
            due_date=datetime.fromisoformat(row["due_date"]) if row["due_date"] else None,
            due_context=json.loads(row["due_context"]) if row["due_context"] else None,
            due_event=row["due_event"],
            status=IntentionStatus(row["status"]),
            snooze_until=datetime.fromisoformat(row["snooze_until"])
            if row["snooze_until"]
            else None,
            related_memory_id=row["related_memory_id"],
        )


def _parse_due_date(due: Union[str, datetime, None]) -> Optional[datetime]:
    """Parse a due date from various formats."""
    if due is None:
        return None
    if isinstance(due, datetime):
        return due

    # Handle relative dates
    due_lower = due.lower()
    now = datetime.now()

    if due_lower == "tomorrow":
        return now + timedelta(days=1)
    if due_lower == "today":
        return now.replace(hour=23, minute=59, second=59)
    if due_lower == "next week":
        return now + timedelta(weeks=1)
    if due_lower == "next month":
        return now + timedelta(days=30)
    if due_lower.startswith("in "):
        # Parse "in 5 days", "in 2 hours", etc.
        parts = due_lower.split()
        if len(parts) >= 3:
            try:
                amount = int(parts[1])
                unit = parts[2].rstrip("s")  # Remove trailing 's'
                if unit in ("day", "days"):
                    return now + timedelta(days=amount)
                if unit in ("hour", "hours"):
                    return now + timedelta(hours=amount)
                if unit in ("minute", "minutes"):
                    return now + timedelta(minutes=amount)
                if unit in ("week", "weeks"):
                    return now + timedelta(weeks=amount)
            except ValueError:
                pass

    # Try ISO format
    try:
        return datetime.fromisoformat(due)
    except ValueError:
        pass

    # Try common date formats
    for fmt in ["%Y-%m-%d", "%Y-%m-%d %H:%M", "%d/%m/%Y", "%m/%d/%Y"]:
        try:
            return datetime.strptime(due, fmt)
        except ValueError:
            continue

    raise ValueError(f"Could not parse due date: {due}")


class Intentions:
    """
    Manage prospective memories (intentions).

    Usage:
        i = Intentions()
        id = i.set("Refactor auth module", due="2026-01-30")
        print(i.get(id))
        i.complete(id)
    """

    def __init__(self, db_path: Optional[Path] = None):
        """Initialize intentions storage."""
        if db_path is None:
            data_dir = ensure_data_dir()
            db_path = data_dir / "memory.db"

        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS intentions (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    due_date TEXT,
                    due_context TEXT,
                    due_event TEXT,
                    status TEXT DEFAULT 'pending',
                    snooze_until TEXT,
                    related_memory_id TEXT
                )
            """)
            # Create indexes for common queries
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_intentions_status
                ON intentions(status)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_intentions_due_date
                ON intentions(due_date)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_intentions_due_event
                ON intentions(due_event)
            """)
            conn.commit()

    def set(
        self,
        content: str,
        due: Optional[Union[str, datetime]] = None,
        context: Optional[dict] = None,
        event: Optional[str] = None,
        related_memory_id: Optional[str] = None,
    ) -> str:
        """
        Set a new intention.

        Args:
            content: What to remember to do
            due: When to trigger (date/time string or datetime)
            context: Context dict that will trigger this intention
            event: Event string that will trigger this intention
            related_memory_id: Optional link to a retrospective memory

        Returns:
            The intention ID
        """
        intention = Intention(
            id=str(uuid.uuid4()),
            content=content,
            created_at=datetime.now(),
            due_date=_parse_due_date(due),
            due_context=context,
            due_event=event,
            related_memory_id=related_memory_id,
        )

        with sqlite3.connect(self.db_path) as conn:
            data = intention.to_dict()
            conn.execute(
                """
                INSERT INTO intentions
                (id, content, created_at, due_date, due_context, due_event, status, snooze_until, related_memory_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["id"],
                    data["content"],
                    data["created_at"],
                    data["due_date"],
                    data["due_context"],
                    data["due_event"],
                    data["status"],
                    data["snooze_until"],
                    data["related_memory_id"],
                ),
            )
            conn.commit()

        return intention.id

    def get(self, id: str) -> Optional[Intention]:
        """Get an intention by ID."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM intentions WHERE id = ?", (id,))
            row = cursor.fetchone()
            if row:
                return Intention.from_row(row)
        return None

    def complete(self, id: str) -> bool:
        """Mark an intention as completed."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "UPDATE intentions SET status = ? WHERE id = ? AND status = ?",
                (IntentionStatus.COMPLETED.value, id, IntentionStatus.PENDING.value),
            )
            conn.commit()
            return cursor.rowcount > 0

    def snooze(self, id: str, until: Union[str, datetime]) -> bool:
        """
        Snooze an intention until a later time.

        Args:
            id: Intention ID
            until: When to resurface (date string or datetime)

        Returns:
            True if snoozed, False if not found or already completed
        """
        snooze_until = _parse_due_date(until)
        if snooze_until is None:
            return False

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE intentions
                SET status = ?, snooze_until = ?
                WHERE id = ? AND status = ?
                """,
                (
                    IntentionStatus.SNOOZED.value,
                    snooze_until.isoformat(),
                    id,
                    IntentionStatus.PENDING.value,
                ),
            )
            conn.commit()
            return cursor.rowcount > 0

    def unsnooze(self, id: str) -> bool:
        """Unsnooze an intention, making it pending again."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE intentions
                SET status = ?, snooze_until = NULL
                WHERE id = ? AND status = ?
                """,
                (IntentionStatus.PENDING.value, id, IntentionStatus.SNOOZED.value),
            )
            conn.commit()
            return cursor.rowcount > 0

    def cancel(self, id: str) -> bool:
        """Cancel an intention."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE intentions SET status = ?
                WHERE id = ? AND status IN (?, ?)
                """,
                (
                    IntentionStatus.CANCELLED.value,
                    id,
                    IntentionStatus.PENDING.value,
                    IntentionStatus.SNOOZED.value,
                ),
            )
            conn.commit()
            return cursor.rowcount > 0

    def list(self, status: Union[str, IntentionStatus] = "pending") -> List[Intention]:
        """
        List intentions by status.

        Args:
            status: Status to filter by (default: "pending")

        Returns:
            List of matching intentions
        """
        if isinstance(status, IntentionStatus):
            status_value = status.value
        else:
            status_value = status

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM intentions WHERE status = ? ORDER BY created_at DESC",
                (status_value,),
            )
            return [Intention.from_row(row) for row in cursor.fetchall()]

    def list_all(self) -> List[Intention]:
        """List all intentions regardless of status."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT * FROM intentions ORDER BY created_at DESC")
            return [Intention.from_row(row) for row in cursor.fetchall()]

    def delete(self, id: str) -> bool:
        """Permanently delete an intention."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM intentions WHERE id = ?", (id,))
            conn.commit()
            return cursor.rowcount > 0

    def get_time_triggered(self) -> List[Intention]:
        """Get all pending intentions with time triggers."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM intentions
                WHERE status = ? AND due_date IS NOT NULL
                ORDER BY due_date ASC
                """,
                (IntentionStatus.PENDING.value,),
            )
            return [Intention.from_row(row) for row in cursor.fetchall()]

    def get_context_triggered(self) -> List[Intention]:
        """Get all pending intentions with context triggers."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM intentions
                WHERE status = ? AND due_context IS NOT NULL
                ORDER BY created_at DESC
                """,
                (IntentionStatus.PENDING.value,),
            )
            return [Intention.from_row(row) for row in cursor.fetchall()]

    def get_event_triggered(self) -> List[Intention]:
        """Get all pending intentions with event triggers."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM intentions
                WHERE status = ? AND due_event IS NOT NULL
                ORDER BY created_at DESC
                """,
                (IntentionStatus.PENDING.value,),
            )
            return [Intention.from_row(row) for row in cursor.fetchall()]
