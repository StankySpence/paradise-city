"""
Memory Prospective Module - Paradise City Memory v2

Prospective memory: remembering to do things in the future.
Handles intentions with time, context, and event triggers.

Usage:
    from memory.prospective import Intentions, IntentionStatus
    from memory.prospective import check_time_triggers, check_context_triggers, check_event_triggers

    # Create an intention
    i = Intentions()
    id = i.set("Refactor auth module", due="2026-01-30")

    # Check what's due
    due = check_time_triggers()
    for intention in due:
        print(f"Due: {intention.content}")
        i.complete(intention.id)
"""

from memory.prospective.intentions import (
    Intention,
    Intentions,
    IntentionStatus,
)
from memory.prospective.triggers import (
    TriggerType,
    check_all,
    check_context_triggers,
    check_event_triggers,
    check_time_triggers,
)

__all__ = [
    # Intentions
    "Intention",
    "IntentionStatus",
    "Intentions",
    # Triggers
    "TriggerType",
    "check_time_triggers",
    "check_context_triggers",
    "check_event_triggers",
    "check_all",
]
