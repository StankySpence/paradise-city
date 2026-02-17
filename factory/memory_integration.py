#!/usr/bin/env python3
"""
Factory -> Memory Integration

Persists ticket outcomes to Memory for future learning.
Factory completes tickets, Memory stores the learnings.

Usage:
    from factory.memory_integration import persist_outcome

    # After ticket completion
    persist_outcome(ticket, result)

The integration is:
- Lazy: Memory module loaded only when needed
- Graceful: Failures don't break ticket completion
- Informative: Formats outcome with all relevant context
"""

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from factory.orchestrator import Ticket

# Lazy memory module reference
_memory = None


def get_memory():
    """Lazily load the Memory v2 module."""
    global _memory
    if _memory is None:
        try:
            from memory import Memory

            _memory = Memory()
        except ImportError:
            _memory = None
        except Exception as e:
            # Log but don't crash - memory unavailable
            print(f"Warning: Could not initialize Memory: {e}")
            _memory = None
    return _memory


@dataclass
class OutcomeData:
    """Structured outcome data for memory storage."""

    ticket_id: str
    description: str
    station: Optional[str]
    success: bool
    duration_seconds: float
    turns: int
    cost: float
    error: Optional[str] = None
    metadata: Optional[dict] = None


def format_outcome_content(outcome: OutcomeData) -> str:
    """
    Format outcome data into human-readable content for memory storage.

    Args:
        outcome: Structured outcome data

    Returns:
        Formatted string suitable for memory storage
    """
    status = "succeeded" if outcome.success else "failed"
    station = outcome.station or "unknown"

    # Build content string
    content_parts = [
        f"Task '{outcome.description}' {status}",
        f"Station: {station}",
        f"Duration: {outcome.duration_seconds:.1f}s",
        f"Turns: {outcome.turns}",
        f"Cost: ${outcome.cost:.3f}",
    ]

    if outcome.error:
        content_parts.append(f"Error: {outcome.error}")

    return " | ".join(content_parts)


def build_metadata(outcome: OutcomeData) -> dict:
    """
    Build metadata dict for memory storage.

    Args:
        outcome: Structured outcome data

    Returns:
        Metadata dict for memory entry
    """
    meta = {
        "source": "factory",
        "ticket_id": outcome.ticket_id,
        "station": outcome.station or "unknown",
        "success": outcome.success,
        "duration_seconds": outcome.duration_seconds,
        "turns": outcome.turns,
        "cost": outcome.cost,
        "timestamp": datetime.now().isoformat(),
    }

    if outcome.error:
        meta["error"] = outcome.error

    # Merge any additional metadata from the ticket
    if outcome.metadata:
        meta.update(outcome.metadata)

    return meta


def persist_outcome(
    ticket: "Ticket",
    result: Optional[dict] = None,
    success: bool = True,
    error: Optional[str] = None,
) -> Optional[str]:
    """
    Persist a ticket outcome to Memory for future learning.

    This function is designed to be called after ticket completion.
    It gracefully handles failures so ticket completion is not blocked.

    Args:
        ticket: The completed/failed ticket
        result: Optional result dict from the work
        success: Whether the ticket succeeded
        error: Error message if failed

    Returns:
        Memory ID if stored successfully, None otherwise
    """
    memory = get_memory()
    if memory is None:
        # Memory unavailable - skip silently
        return None

    try:
        # Calculate duration
        duration = 0.0
        if ticket.started_at and ticket.completed_at:
            duration = (ticket.completed_at - ticket.started_at).total_seconds()
        elif ticket.started_at:
            duration = (datetime.now() - ticket.started_at).total_seconds()

        # Build outcome data
        outcome = OutcomeData(
            ticket_id=ticket.id,
            description=ticket.description,
            station=ticket.station,
            success=success,
            duration_seconds=duration,
            turns=ticket.turns,
            cost=ticket.cost,
            error=error,
            metadata=ticket.metadata if hasattr(ticket, "metadata") else None,
        )

        # Format content and metadata
        content = format_outcome_content(outcome)
        metadata = build_metadata(outcome)

        # Add to memory
        memory_id = memory.add(content=content, metadata=metadata)

        return memory_id

    except Exception as e:
        # Log but don't fail - ticket completion should proceed
        print(f"Warning: Could not persist outcome to memory: {e}")
        return None


def persist_escalation(
    ticket_id: str,
    escalation_type: str,
    violation: str,
    action_taken: str,
) -> Optional[str]:
    """
    Persist an escalation event to Memory.

    Args:
        ticket_id: The ticket that was escalated
        escalation_type: Type of escalation (time, cost, turns, etc.)
        violation: Description of the violation
        action_taken: What action was taken

    Returns:
        Memory ID if stored successfully, None otherwise
    """
    memory = get_memory()
    if memory is None:
        return None

    try:
        content = (
            f"Escalation on {ticket_id}: {escalation_type} | "
            f"Violation: {violation} | Action: {action_taken}"
        )

        metadata = {
            "source": "factory",
            "ticket_id": ticket_id,
            "escalation_type": escalation_type,
            "violation": violation,
            "action_taken": action_taken,
            "timestamp": datetime.now().isoformat(),
        }

        return memory.add(content=content, metadata=metadata)

    except Exception as e:
        print(f"Warning: Could not persist escalation to memory: {e}")
        return None
