"""
Review Scheduler - Paradise City Memory v2

Manages spaced repetition review scheduling using FSRS-6.

This scheduler integrates FSRS with the Memory storage layer to:
- Find memories due for review
- Apply FSRS updates after reviews
- Track review statistics

Usage:
    from memory.decay.scheduler import Scheduler

    scheduler = Scheduler()

    # Get memories due for review
    due = scheduler.get_due(limit=10)

    # After user reviews a memory
    scheduler.schedule_review(memory_id, rating=3)  # 3 = Good

    # Get statistics
    stats = scheduler.get_stats()
    print(f"Due: {stats['due_count']}, Overdue: {stats['overdue_count']}")
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from memory.decay.fsrs import FSRS, FSRSState, Rating
from memory.core.storage import Storage
from memory.core.entry import MemoryEntry, MemoryState


@dataclass
class ReviewResult:
    """
    Result of a review scheduling operation.

    Attributes:
        memory_id: ID of the reviewed memory
        old_stability: Previous stability value
        new_stability: Updated stability value
        old_difficulty: Previous difficulty value
        new_difficulty: Updated difficulty value
        next_review: When the next review is due
        interval_days: Days until next review
        success: Whether the update succeeded
    """

    memory_id: str
    old_stability: float
    new_stability: float
    old_difficulty: float
    new_difficulty: float
    next_review: datetime
    interval_days: float
    success: bool


class Scheduler:
    """
    Spaced repetition review scheduler.

    Integrates FSRS-6 with Memory storage for complete review management.
    """

    def __init__(
        self,
        storage: Optional[Storage] = None,
        fsrs: Optional[FSRS] = None,
        db_path: Optional[Path] = None,
    ):
        """
        Initialize scheduler.

        Args:
            storage: Storage instance. Creates new one if None.
            fsrs: FSRS instance. Creates new one if None.
            db_path: Optional database path for storage.
        """
        self.storage = storage if storage is not None else Storage(db_path)
        self.fsrs = fsrs if fsrs is not None else FSRS()

    def get_due(
        self,
        limit: int = 10,
        include_new: bool = True,
        include_overdue: bool = True,
    ) -> list[MemoryEntry]:
        """
        Get memories that are due for review.

        Args:
            limit: Maximum number of memories to return
            include_new: Include new memories (never reviewed)
            include_overdue: Include overdue memories

        Returns:
            List of MemoryEntry objects due for review, ordered by priority
        """
        now = datetime.now()
        due_memories: list[MemoryEntry] = []

        # Get all memories from storage
        all_memories = self.storage.list_all(
            limit=limit * 3,  # Get extra to filter
            state_filter=[MemoryState.ACTIVE, MemoryState.DORMANT],
        )

        for memory in all_memories:
            if len(due_memories) >= limit:
                break

            # Check if new (never reviewed)
            if memory.last_reviewed is None:
                if include_new:
                    due_memories.append(memory)
                continue

            # Check if due or overdue
            if memory.due_date is None:
                continue

            if include_overdue and memory.due_date <= now:
                due_memories.append(memory)
            elif memory.due_date <= now:
                due_memories.append(memory)

        # Sort by priority: most overdue first, then by retrievability
        def sort_key(m: MemoryEntry) -> tuple[float, float]:
            if m.due_date is None:
                return (0, 1.0 - m.retrievability)
            overdue = (now - m.due_date).total_seconds() / 86400  # days
            return (overdue, 1.0 - m.retrievability)

        due_memories.sort(key=sort_key, reverse=True)

        return due_memories[:limit]

    def schedule_review(
        self,
        memory_id: str,
        rating: int,
    ) -> ReviewResult:
        """
        Process a review and schedule the next one.

        Args:
            memory_id: ID of the memory being reviewed
            rating: Review rating (1=Again, 2=Hard, 3=Good, 4=Easy)

        Returns:
            ReviewResult with update details

        Raises:
            ValueError: If memory not found or invalid rating
        """
        # Validate rating
        if rating not in (1, 2, 3, 4):
            raise ValueError(f"Invalid rating {rating}. Must be 1-4.")

        # Get the memory
        memory = self.storage.get(memory_id)
        if memory is None:
            raise ValueError(f"Memory not found: {memory_id}")

        # Calculate elapsed time since last review
        now = datetime.now()
        if memory.last_reviewed is not None:
            elapsed_days = (now - memory.last_reviewed).total_seconds() / 86400
        else:
            # First review - use time since creation
            elapsed_days = (now - memory.created_at).total_seconds() / 86400

        # Store old values for result
        old_stability = memory.stability
        old_difficulty = memory.difficulty

        # Apply FSRS update
        state = self.fsrs.update(
            stability=memory.stability,
            difficulty=memory.difficulty,
            rating=rating,
            elapsed_days=max(0.001, elapsed_days),  # Avoid zero
        )

        # Update memory with new values
        memory.stability = state.stability
        memory.difficulty = state.difficulty
        memory.retrievability = state.retrievability
        memory.last_reviewed = now
        memory.review_count += 1
        memory.due_date = now + timedelta(days=state.interval)

        # Update state based on rating
        if rating == Rating.AGAIN:
            memory.state = MemoryState.DORMANT
        else:
            memory.state = MemoryState.ACTIVE

        memory.update_state_from_retrievability()

        # Save to storage
        success = self.storage.update(memory)

        return ReviewResult(
            memory_id=memory_id,
            old_stability=old_stability,
            new_stability=state.stability,
            old_difficulty=old_difficulty,
            new_difficulty=state.difficulty,
            next_review=memory.due_date,
            interval_days=state.interval,
            success=success,
        )

    def get_stats(self) -> dict[str, Any]:
        """
        Get review statistics.

        Returns:
            Dictionary with:
                - due_count: Number of memories due now
                - overdue_count: Number of overdue memories
                - new_count: Number of never-reviewed memories
                - avg_retrievability: Average retrievability of active memories
                - total_reviews: Total number of reviews done
        """
        now = datetime.now()

        # Get all active memories
        memories = self.storage.list_all(
            limit=10000,
            state_filter=[MemoryState.ACTIVE, MemoryState.DORMANT],
        )

        due_count = 0
        overdue_count = 0
        new_count = 0
        total_retrievability = 0.0
        total_reviews = 0

        for memory in memories:
            # Count new
            if memory.last_reviewed is None:
                new_count += 1
                continue

            # Count reviews
            total_reviews += memory.review_count

            # Calculate current retrievability
            elapsed = (now - memory.last_reviewed).total_seconds() / 86400
            current_r = self.fsrs.retrievability(memory.stability, elapsed)
            total_retrievability += current_r

            # Count due/overdue
            if memory.due_date and memory.due_date <= now:
                due_count += 1
                if memory.due_date < now - timedelta(hours=24):
                    overdue_count += 1

        # Calculate average retrievability
        reviewed_count = len(memories) - new_count
        avg_retrievability = (
            total_retrievability / reviewed_count if reviewed_count > 0 else 1.0
        )

        return {
            "due_count": due_count,
            "overdue_count": overdue_count,
            "new_count": new_count,
            "reviewed_count": reviewed_count,
            "total_count": len(memories),
            "avg_retrievability": round(avg_retrievability, 3),
            "total_reviews": total_reviews,
        }

    def update_retrievability(self, memory_id: str) -> Optional[float]:
        """
        Update a memory's retrievability based on current time.

        This should be called periodically or on access to keep
        retrievability values current.

        Args:
            memory_id: ID of the memory to update

        Returns:
            New retrievability value, or None if memory not found
        """
        memory = self.storage.get(memory_id)
        if memory is None:
            return None

        if memory.last_reviewed is None:
            return 1.0

        now = datetime.now()
        elapsed = (now - memory.last_reviewed).total_seconds() / 86400

        new_r = self.fsrs.retrievability(memory.stability, elapsed)
        memory.retrievability = new_r
        memory.update_state_from_retrievability()
        self.storage.update(memory)

        return new_r

    def batch_update_retrievability(self) -> int:
        """
        Update retrievability for all memories.

        Returns:
            Number of memories updated
        """
        memories = self.storage.list_all(limit=10000)
        count = 0

        for memory in memories:
            if memory.last_reviewed is not None:
                self.update_retrievability(memory.id)
                count += 1

        return count

    def forecast(
        self,
        days: int = 7,
    ) -> dict[str, int]:
        """
        Forecast reviews needed in upcoming days.

        Args:
            days: Number of days to forecast

        Returns:
            Dictionary mapping date strings to review counts
        """
        memories = self.storage.list_all(
            limit=10000,
            state_filter=[MemoryState.ACTIVE, MemoryState.DORMANT],
        )

        now = datetime.now()
        forecast: dict[str, int] = {}

        for i in range(days):
            date = now + timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")
            forecast[date_str] = 0

        for memory in memories:
            if memory.due_date is None:
                continue

            for i in range(days):
                date = now + timedelta(days=i)
                if (memory.due_date.date() == date.date()):
                    date_str = date.strftime("%Y-%m-%d")
                    forecast[date_str] = forecast.get(date_str, 0) + 1

        return forecast

    def __repr__(self) -> str:
        stats = self.get_stats()
        return (
            f"Scheduler(due={stats['due_count']}, "
            f"total={stats['total_count']}, "
            f"avg_r={stats['avg_retrievability']})"
        )
