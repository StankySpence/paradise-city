"""
Memory Decay Module - Paradise City Memory v2

FSRS-6 based spaced repetition for memory decay and reinforcement.

Components:
    - FSRS: Free Spaced Repetition Scheduler algorithm (version 6)
    - Scheduler: Review scheduling and due date management

FSRS-6 Overview:
    The Free Spaced Repetition Scheduler is an open-source spaced repetition
    algorithm that outperforms SM-2 and Anki's algorithm by 20-30% in terms
    of review efficiency.

    Key concepts:
    - Stability (S): Expected days until retrievability drops to 90%
    - Difficulty (D): Intrinsic difficulty of the item (0-1)
    - Retrievability (R): Current probability of recall (0-1)
    - Rating: User feedback (1=Again, 2=Hard, 3=Good, 4=Easy)

Usage:
    from memory.decay import FSRS, Scheduler

    # Algorithm only
    fsrs = FSRS()
    new_interval = fsrs.next_interval(stability=1.0, difficulty=0.3, rating=3)
    retrievability = fsrs.retrievability(stability=10.0, elapsed_days=5)

    # Full scheduler with storage integration
    scheduler = Scheduler()
    due_memories = scheduler.get_due(limit=10)
    scheduler.schedule_review(memory_id, rating=3)
"""

from memory.decay.fsrs import FSRS, Rating
from memory.decay.scheduler import Scheduler

__all__ = ["FSRS", "Rating", "Scheduler"]
