"""
Trigger Checking - Paradise City Memory v2

Check for intentions that should be surfaced based on time, context, or events.

Usage:
    from memory.prospective.triggers import check_time_triggers, check_context_triggers

    # Get intentions due now
    due = check_time_triggers()

    # Get intentions matching current context
    matching = check_context_triggers({"project": "paradise-city"})

    # Get intentions triggered by an event
    event_triggered = check_event_triggers("build_success")

    # Check all triggers at once
    all_due = check_all(context={"project": "test"}, event="deploy")
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List, Optional, Set

from memory.prospective.intentions import Intention, Intentions, IntentionStatus


class TriggerType(str, Enum):
    """Types of prospective memory triggers."""

    TIME = "time"
    CONTEXT = "context"
    EVENT = "event"


def check_time_triggers(
    now: Optional[datetime] = None,
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Check for intentions that are due by time.

    Returns intentions where:
    - Status is pending
    - due_date is set and is now or in the past
    - Not snoozed (or snooze_until has passed)

    Args:
        now: Current time (default: datetime.now())
        db_path: Optional database path for testing

    Returns:
        List of due intentions
    """
    if now is None:
        now = datetime.now()

    intentions = Intentions(db_path=db_path)
    time_triggered = intentions.get_time_triggered()

    due = []
    for intention in time_triggered:
        if intention.is_due_by_time(now):
            due.append(intention)

    # Also check snoozed intentions whose snooze has expired
    snoozed = intentions.list(status=IntentionStatus.SNOOZED)
    for intention in snoozed:
        if intention.snooze_until and now >= intention.snooze_until:
            # Auto-unsnooze and add to due if it has a time trigger
            intentions.unsnooze(intention.id)
            if intention.is_time_triggered() and intention.due_date <= now:
                # Refresh the intention after unsnoozing
                refreshed = intentions.get(intention.id)
                if refreshed:
                    due.append(refreshed)

    return due


def check_context_triggers(
    context: dict,
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Check for intentions that match the given context.

    Returns intentions where:
    - Status is pending
    - due_context is set and all its keys match the provided context

    Args:
        context: Current context dictionary
        db_path: Optional database path for testing

    Returns:
        List of matching intentions
    """
    intentions = Intentions(db_path=db_path)
    context_triggered = intentions.get_context_triggered()

    matching = []
    for intention in context_triggered:
        if intention.matches_context(context):
            matching.append(intention)

    return matching


def check_event_triggers(
    event: str,
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Check for intentions that match the given event.

    Returns intentions where:
    - Status is pending
    - due_event matches the provided event

    Args:
        event: Event string (e.g., "build_success", "deploy", "pr_merged")
        db_path: Optional database path for testing

    Returns:
        List of matching intentions
    """
    intentions = Intentions(db_path=db_path)
    event_triggered = intentions.get_event_triggered()

    matching = []
    for intention in event_triggered:
        if intention.matches_event(event):
            matching.append(intention)

    return matching


def check_all(
    context: Optional[dict] = None,
    event: Optional[str] = None,
    now: Optional[datetime] = None,
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Check all trigger types and return all matching intentions.

    This is the primary entry point for checking what intentions need attention.

    Args:
        context: Current context dictionary (optional)
        event: Current event string (optional)
        now: Current time (default: datetime.now())
        db_path: Optional database path for testing

    Returns:
        List of all due/matching intentions (deduplicated by ID)
    """
    seen_ids: Set[str] = set()
    results: List[Intention] = []

    # Check time triggers
    for intention in check_time_triggers(now=now, db_path=db_path):
        if intention.id not in seen_ids:
            seen_ids.add(intention.id)
            results.append(intention)

    # Check context triggers
    if context:
        for intention in check_context_triggers(context=context, db_path=db_path):
            if intention.id not in seen_ids:
                seen_ids.add(intention.id)
                results.append(intention)

    # Check event triggers
    if event:
        for intention in check_event_triggers(event=event, db_path=db_path):
            if intention.id not in seen_ids:
                seen_ids.add(intention.id)
                results.append(intention)

    return results


def get_upcoming(
    hours: int = 24,
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Get intentions due within the next N hours.

    Args:
        hours: Number of hours to look ahead (default: 24)
        db_path: Optional database path for testing

    Returns:
        List of upcoming intentions
    """
    from datetime import timedelta

    now = datetime.now()
    horizon = now + timedelta(hours=hours)

    intentions = Intentions(db_path=db_path)
    time_triggered = intentions.get_time_triggered()

    upcoming = []
    for intention in time_triggered:
        if intention.due_date and now <= intention.due_date <= horizon:
            upcoming.append(intention)

    return sorted(upcoming, key=lambda i: i.due_date or now)


def get_overdue(
    db_path: Optional[Path] = None,
) -> List[Intention]:
    """
    Get intentions that are past their due date.

    Args:
        db_path: Optional database path for testing

    Returns:
        List of overdue intentions
    """
    now = datetime.now()
    intentions = Intentions(db_path=db_path)
    time_triggered = intentions.get_time_triggered()

    overdue = []
    for intention in time_triggered:
        if intention.due_date and intention.due_date < now:
            overdue.append(intention)

    return sorted(overdue, key=lambda i: i.due_date or now)
