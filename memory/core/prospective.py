"""
Prospective Memory - Paradise City Memory v2

High-level interface for prospective memory (remembering to do things in the future).
Wraps the lower-level intentions module with convenience methods.

Usage:
    from memory.core.prospective import ProspectiveMemory

    pm = ProspectiveMemory()
    pm.add_intention("Refactor auth module", due="tomorrow")

    # Check what's due
    due = pm.check_due_intentions()
    for intention in due:
        print(f"Due: {intention.content}")
        pm.complete_intention(intention.id, "Refactored successfully")

    # Dashboard stats
    overdue_count = pm.get_overdue_count()
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Union

from memory.prospective.intentions import Intention, Intentions, IntentionStatus


class ProspectiveMemory:
    """
    High-level interface for prospective memory.

    Provides convenient methods for managing intentions (future tasks/reminders)
    with time, context, and event triggers.
    """

    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize prospective memory.

        Args:
            db_path: Optional custom database path (defaults to memory.db)
        """
        self.intentions = Intentions(db_path)

    def add_intention(
        self,
        content: str,
        due: Optional[Union[str, datetime]] = None,
        context: Optional[dict] = None,
        event: Optional[str] = None,
        related_memory_id: Optional[str] = None,
    ) -> str:
        """
        Add a new intention.

        Args:
            content: What to remember to do
            due: When to trigger (date/time string or datetime)
            context: Context dict that will trigger this intention
            event: Event string that will trigger this intention
            related_memory_id: Optional link to a retrospective memory

        Returns:
            The intention ID
        """
        return self.intentions.set(
            content=content,
            due=due,
            context=context,
            event=event,
            related_memory_id=related_memory_id,
        )

    def check_due_intentions(self, now: Optional[datetime] = None) -> List[Intention]:
        """
        Check for intentions whose due_date has passed.

        Args:
            now: Optional custom current time (defaults to datetime.now())

        Returns:
            List of intentions that are currently due
        """
        if now is None:
            now = datetime.now()

        # Get all time-triggered intentions
        time_triggered = self.intentions.get_time_triggered()

        # Filter to those that are actually due
        due_intentions = []
        for intention in time_triggered:
            if intention.is_due_by_time(now):
                due_intentions.append(intention)

        return due_intentions

    def snooze_intention(self, intention_id: str, minutes: int) -> bool:
        """
        Snooze an intention for a specified number of minutes.

        Args:
            intention_id: The intention to snooze
            minutes: How many minutes to snooze for

        Returns:
            True if snoozed successfully, False otherwise
        """
        snooze_until = datetime.now() + timedelta(minutes=minutes)
        return self.intentions.snooze(intention_id, snooze_until)

    def complete_intention(self, intention_id: str, result: str) -> bool:
        """
        Mark an intention as completed with a result note.

        Args:
            intention_id: The intention to complete
            result: Description of the outcome

        Returns:
            True if completed successfully, False otherwise

        Note:
            Currently stores completion status only. Future enhancement could
            store the result string in a separate completions table.
        """
        # TODO: Store result string in completions table for audit trail
        return self.intentions.complete(intention_id)

    def get_overdue_count(self) -> int:
        """
        Get count of overdue intentions for dashboard display.

        Returns:
            Number of intentions that are currently overdue
        """
        return len(self.check_due_intentions())

    def get_intention(self, intention_id: str) -> Optional[Intention]:
        """Get an intention by ID."""
        return self.intentions.get(intention_id)

    def list_intentions(
        self, status: Union[str, IntentionStatus] = "pending"
    ) -> List[Intention]:
        """
        List intentions by status.

        Args:
            status: Status to filter by (default: "pending")

        Returns:
            List of matching intentions
        """
        return self.intentions.list(status)

    def cancel_intention(self, intention_id: str) -> bool:
        """Cancel an intention."""
        return self.intentions.cancel(intention_id)

    def unsnooze_intention(self, intention_id: str) -> bool:
        """Wake up a snoozed intention."""
        return self.intentions.unsnooze(intention_id)
