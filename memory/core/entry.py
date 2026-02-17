"""
Memory Entry - Paradise City Memory v2

MemoryEntry dataclass with FSRS-6 fields for spaced repetition memory decay.

FSRS-6 Fields:
    - stability: How stable the memory is (days until 90% retrievability)
    - difficulty: Intrinsic difficulty (0.0 = easy, 1.0 = hard)
    - retrievability: Current recall probability (0.0 - 1.0)
    - due_date: When the memory should be reviewed next
    - state: Lifecycle state (Active, Dormant, Silent, Unavailable)

Usage:
    from memory.core.entry import MemoryEntry, MemoryState

    entry = MemoryEntry(
        content="FastAPI routes need static before dynamic",
        metadata={"source": "session", "project": "weed-app"}
    )
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class MemoryState(Enum):
    """
    Memory lifecycle states based on retrievability.

    Active: Retrievability > 0.5 - Memory is readily accessible
    Dormant: Retrievability 0.1-0.5 - Memory needs reinforcement
    Silent: Retrievability < 0.1 - Memory is fading, low priority in search
    Unavailable: Manually archived or expired - excluded from search
    """

    ACTIVE = "active"
    DORMANT = "dormant"
    SILENT = "silent"
    UNAVAILABLE = "unavailable"


@dataclass
class MemoryEntry:
    """
    A memory entry with FSRS-6 spaced repetition fields.

    Core fields:
        id: Unique identifier (UUID)
        content: The actual memory content
        metadata: Arbitrary key-value metadata
        created_at: When the memory was created
        updated_at: When the memory was last updated

    FSRS-6 fields:
        stability: Days until retrievability drops to 90% (default: 1.0)
        difficulty: Intrinsic difficulty 0.0-1.0 (default: 0.3)
        retrievability: Current recall probability 0.0-1.0 (default: 1.0)
        due_date: When review is recommended (default: now)
        state: Current lifecycle state (default: ACTIVE)
        last_reviewed: When last reviewed/reinforced
        review_count: Number of times reviewed

    Search fields:
        embedding: Vector embedding for semantic search (optional)
    """

    # Core fields
    content: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    # FSRS-6 fields
    stability: float = 1.0  # Days until 90% retrievability
    difficulty: float = 0.3  # 0.0 = easy, 1.0 = hard
    retrievability: float = 1.0  # Current recall probability
    due_date: Optional[datetime] = None  # When to review
    state: MemoryState = MemoryState.ACTIVE
    last_reviewed: Optional[datetime] = None
    review_count: int = 0

    # Search fields
    embedding: Optional[list[float]] = None

    def __post_init__(self):
        """Set defaults after initialization."""
        if self.due_date is None:
            self.due_date = self.created_at

        # Ensure metadata is a dict
        if self.metadata is None:
            self.metadata = {}

        # Convert state string to enum if needed
        if isinstance(self.state, str):
            self.state = MemoryState(self.state)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "stability": self.stability,
            "difficulty": self.difficulty,
            "retrievability": self.retrievability,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "state": self.state.value,
            "last_reviewed": self.last_reviewed.isoformat() if self.last_reviewed else None,
            "review_count": self.review_count,
            # Note: embedding excluded from dict, stored separately
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MemoryEntry":
        """Create from dictionary."""
        # Parse datetime fields
        created_at = data.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        elif created_at is None:
            created_at = datetime.now()

        updated_at = data.get("updated_at")
        if isinstance(updated_at, str):
            updated_at = datetime.fromisoformat(updated_at)
        elif updated_at is None:
            updated_at = datetime.now()

        due_date = data.get("due_date")
        if isinstance(due_date, str):
            due_date = datetime.fromisoformat(due_date)

        last_reviewed = data.get("last_reviewed")
        if isinstance(last_reviewed, str):
            last_reviewed = datetime.fromisoformat(last_reviewed)

        # Parse state
        state = data.get("state", MemoryState.ACTIVE)
        if isinstance(state, str):
            state = MemoryState(state)

        return cls(
            id=data.get("id", str(uuid.uuid4())),
            content=data["content"],
            metadata=data.get("metadata", {}),
            created_at=created_at,
            updated_at=updated_at,
            stability=data.get("stability", 1.0),
            difficulty=data.get("difficulty", 0.3),
            retrievability=data.get("retrievability", 1.0),
            due_date=due_date,
            state=state,
            last_reviewed=last_reviewed,
            review_count=data.get("review_count", 0),
            embedding=data.get("embedding"),
        )

    def update_state_from_retrievability(self) -> None:
        """Update state based on current retrievability."""
        if self.retrievability > 0.5:
            self.state = MemoryState.ACTIVE
        elif self.retrievability > 0.1:
            self.state = MemoryState.DORMANT
        else:
            self.state = MemoryState.SILENT

    def __str__(self) -> str:
        """String representation."""
        preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"MemoryEntry(id={self.id[:8]}, content='{preview}', state={self.state.value}, r={self.retrievability:.2f})"

    def __repr__(self) -> str:
        """Detailed representation."""
        return (
            f"MemoryEntry("
            f"id='{self.id}', "
            f"content='{self.content[:30]}...', "
            f"state={self.state}, "
            f"stability={self.stability:.2f}, "
            f"difficulty={self.difficulty:.2f}, "
            f"retrievability={self.retrievability:.2f}, "
            f"review_count={self.review_count}"
            f")"
        )
