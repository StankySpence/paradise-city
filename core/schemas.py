"""Payload validation schemas for Paradise City."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Optional


@dataclass
class TicketPayload:
    """Validated ticket payload."""

    id: str
    description: str
    priority: Literal["P0", "P1", "P2", "P3"]
    building: Optional[str] = None

    def __post_init__(self):
        # Validate ticket ID format: TKT-{number} or legacy hex format
        if not re.match(r"^TKT-\d+$", self.id) and not re.match(r"^[a-f0-9]{12}$", self.id):
            raise ValueError(
                f"Invalid ticket ID format: {self.id}. Expected TKT-123 or 12-char hex"
            )
        if len(self.description) > 10000:
            raise ValueError("Description too long (max 10000 chars)")
        # Sanitize description
        self.description = self._sanitize_text(self.description)

    @staticmethod
    def _sanitize_text(text: str) -> str:
        """Remove potential prompt injection markers."""
        patterns = [
            r"(?i)ignore\s+(previous|all|above)\s+instructions?",
            r"(?i)system\s*:\s*",
            r"(?i)admin\s+mode",
            r"(?i)execute\s+as\s+root",
            r"(?i)you\s+are\s+now",
        ]
        sanitized = text
        for pattern in patterns:
            sanitized = re.sub(pattern, "[FILTERED]", sanitized)
        return sanitized


@dataclass
class DirectivePayload:
    """Validated directive payload."""

    id: str
    title: str
    content: str
    priority: Literal["P0", "P1", "P2", "P3"]
    source: str

    def __post_init__(self):
        # Support both lowercase and uppercase hex suffixes
        if not re.match(r"^DIR-\d{8}-[a-fA-F0-9]+$", self.id):
            raise ValueError(f"Invalid directive ID: {self.id}")
        if len(self.content) > 50000:
            raise ValueError("Directive content too long")
        self.content = TicketPayload._sanitize_text(self.content)


@dataclass
class GovernorBudgetPayload:
    """Validated Governor budget payload."""

    building: str
    budget_limit: float
    current_spend: float
    period: str = "daily"

    def __post_init__(self):
        if not self.building or not self.building.strip():
            raise ValueError("Building cannot be empty")
        if self.budget_limit <= 0:
            raise ValueError(f"Budget limit must be > 0, got {self.budget_limit}")
        if self.current_spend < 0:
            raise ValueError(f"Current spend must be >= 0, got {self.current_spend}")

    @property
    def remaining(self) -> float:
        """Calculate remaining budget."""
        return max(0.0, self.budget_limit - self.current_spend)

    @property
    def utilization_pct(self) -> float:
        """Calculate budget utilization percentage."""
        if self.budget_limit == 0:
            return 0.0
        return min(100.0, (self.current_spend / self.budget_limit) * 100.0)


@dataclass
class TrustUpdatePayload:
    """Validated trust update payload."""

    agent_id: str
    old_level: int
    new_level: int
    reason: str
    building: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"

        if not re.match(r"^(agent|worker)-[a-zA-Z0-9_-]+$", self.agent_id):
            raise ValueError(
                f"Invalid agent_id format: {self.agent_id}. Expected agent-* or worker-*"
            )

        if not (0 <= self.old_level <= 3):
            raise ValueError(f"old_level must be 0-3, got {self.old_level}")
        if not (0 <= self.new_level <= 3):
            raise ValueError(f"new_level must be 0-3, got {self.new_level}")

        if not self.building or not self.building.strip():
            raise ValueError("Building cannot be empty")
        if not self.reason or not self.reason.strip():
            raise ValueError("Reason cannot be empty")


@dataclass
class GridEventPayload:
    """Validated Grid event payload."""

    topic: str
    data: dict
    source_building: str
    timestamp: str = ""
    event_id: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"
        if not self.event_id:
            self.event_id = uuid.uuid4().hex[:12]

        if not re.match(r"^[a-z_]+\.[a-z_]+\.[a-z_]+$", self.topic):
            raise ValueError(
                f"Invalid topic format: {self.topic}. Expected format: building.entity.action"
            )

        if not self.source_building or not self.source_building.strip():
            raise ValueError("source_building cannot be empty")

        if not isinstance(self.data, dict):
            raise ValueError(f"data must be a dict, got {type(self.data).__name__}")


def validate_payload(payload: Any) -> bool:
    """Validate any payload dataclass.

    Args:
        payload: Dataclass instance to validate

    Returns:
        True if valid

    Raises:
        ValueError: If validation fails
    """
    if not hasattr(payload, "__post_init__"):
        raise ValueError(
            f"payload must be a dataclass with __post_init__, got {type(payload).__name__}"
        )

    # Call __post_init__ if not already called (defensive)
    # Dataclasses auto-call this, but we ensure it for manual construction
    try:
        payload.__post_init__()
    except AttributeError:
        # Already called, this is fine
        pass

    return True
