"""
Cost Wrapper - Decorator and Context Manager for Governor Integration.

Provides easy ways to integrate Governor cost tracking into buildings:
- Decorator for functions that spawn agents
- Context manager for code blocks that consume budget
- Automatic conflict detection via WorkRegistry

Usage:
    from controltower.cost_wrapper import track_cost, with_governor

    # As decorator
    @track_cost(building="factory", estimated_cost=0.10)
    def execute_task(ticket):
        # do work
        return result

    # As context manager
    with track_cost(building="library", estimated_cost=0.05) as tracker:
        # do work
        tracker.record_actual(0.03)  # Record actual cost
"""

from contextlib import contextmanager
from dataclasses import dataclass
from functools import wraps
from typing import Callable, Optional
import logging

from .governor import get_governor, reset_governor
from .registry import get_registry, reset_registry

logger = logging.getLogger(__name__)


@dataclass
class CostTracker:
    """Tracks cost for a single operation."""
    building: str
    work_id: str
    estimated_cost: float
    actual_cost: float = 0.0
    approved: bool = False
    message: str = ""
    topics: list = None

    def __post_init__(self):
        if self.topics is None:
            self.topics = []

    def record_actual(self, amount: float) -> None:
        """Record actual cost spent."""
        self.actual_cost += amount
        gov = get_governor()
        gov.record_spend(self.building, amount, f"Work: {self.work_id}")


class CostNotApprovedError(Exception):
    """Raised when cost request is not approved by Governor."""
    pass


class ConflictDetectedError(Exception):
    """Raised when conflicting work is already in progress."""
    pass


@contextmanager
def track_cost(
    building: str,
    estimated_cost: float = 0.10,
    work_id: Optional[str] = None,
    topics: Optional[list[str]] = None,
    agent_type: str = "worker",
    check_conflicts: bool = True,
    raise_on_conflict: bool = False,
    raise_on_not_approved: bool = False,
):
    """
    Context manager for tracking costs with Governor.

    Args:
        building: Building doing the work
        estimated_cost: Estimated cost in dollars
        work_id: Optional work ID (generated if not provided)
        topics: Optional topics for conflict detection
        agent_type: Type of agent being spawned
        check_conflicts: Whether to check for conflicts
        raise_on_conflict: Raise error if conflict detected
        raise_on_not_approved: Raise error if not approved

    Yields:
        CostTracker instance

    Example:
        with track_cost("factory", 0.10, topics=["auth"]) as tracker:
            # do work
            tracker.record_actual(0.08)
    """
    import uuid

    gov = get_governor()
    registry = get_registry()

    work_id = work_id or f"{building}-{uuid.uuid4().hex[:8]}"
    topics = topics or []

    tracker = CostTracker(
        building=building,
        work_id=work_id,
        estimated_cost=estimated_cost,
        topics=topics,
    )

    # Check for conflicts
    if check_conflicts and topics:
        conflicts = registry.check_conflicts(topics)
        if conflicts:
            conflict_msg = f"Conflict with {conflicts[0].building}/{conflicts[0].work_id}"
            tracker.message = conflict_msg
            logger.warning(f"Conflict detected: {conflict_msg}")
            if raise_on_conflict:
                raise ConflictDetectedError(conflict_msg)

    # Request approval from Governor
    approved, message = gov.request_spawn(building, estimated_cost, agent_type)
    tracker.approved = approved
    tracker.message = message

    if not approved:
        logger.warning(f"Governor declined: {message}")
        if raise_on_not_approved:
            raise CostNotApprovedError(message)

    # Register work if approved
    if approved:
        registry.register_work(
            building=building,
            work_id=work_id,
            topics=topics,
            estimated_cost=estimated_cost,
        )

    try:
        yield tracker
    finally:
        # Complete work registration
        if approved:
            registry.complete_work(work_id)

        # Record actual cost if not already recorded
        if tracker.actual_cost == 0 and approved:
            # Assume estimated cost if no actual recorded
            gov.record_spend(building, estimated_cost, f"Work: {work_id} (estimated)")


def with_governor(
    building: str,
    estimated_cost: float = 0.10,
    agent_type: str = "worker",
    topics: Optional[list[str]] = None,
    check_conflicts: bool = True,
):
    """
    Decorator for functions that should be tracked by Governor.

    Args:
        building: Building doing the work
        estimated_cost: Estimated cost in dollars
        agent_type: Type of agent
        topics: Optional topics for conflict detection
        check_conflicts: Whether to check for conflicts

    Example:
        @with_governor("factory", estimated_cost=0.15, topics=["auth"])
        def process_ticket(ticket):
            # do work
            return result
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with track_cost(
                building=building,
                estimated_cost=estimated_cost,
                agent_type=agent_type,
                topics=topics or [],
                check_conflicts=check_conflicts,
            ) as tracker:
                result = func(*args, **kwargs)
                return result
        return wrapper
    return decorator


def governor_status() -> dict:
    """Get current Governor status."""
    return get_governor().status()


def registry_status() -> dict:
    """Get current WorkRegistry status."""
    return get_registry().status()


def check_budget(estimated_cost: float, building: str = "factory") -> bool:
    """Quick check if budget is available."""
    gov = get_governor()
    feasibility = gov.check_feasibility("quick_check", estimated_cost, building)
    return feasibility.can_complete
