"""
Governor - Dam Model Resource Allocation.

The Governor manages budget like a dam manages water:
- Budget pool with per-building quotas
- Dynamic gate opening/closing based on pressure
- Graceful degradation (never leave code broken)
- Pre-phase feasibility checks

Moved into Control Tower as the central resource allocation authority.

Usage:
    from controltower.governor import Governor, BudgetState

    gov = Governor(total_budget=25.0)
    feasibility = gov.check_feasibility("Phase 1", estimated_cost=5.0)
    if feasibility.can_complete:
        approved, msg = gov.request_spawn("factory", 0.10, "worker")
        if approved:
            # do work
            gov.record_spend("factory", 0.08, "completed task")
"""

from typing import Optional

from .governor import (
    Governor,
    BudgetState,
    ResourceGate,
    GateState,
    PressureLevel,
    FeasibilityResult,
)
from .checkpoint import Checkpoint, CheckpointManager

__all__ = [
    "Governor",
    "BudgetState",
    "ResourceGate",
    "GateState",
    "PressureLevel",
    "FeasibilityResult",
    "Checkpoint",
    "CheckpointManager",
]


# Singleton accessor for convenience
_governor_instance: Optional[Governor] = None


def get_governor(total_budget: float = 25.0) -> Governor:
    """Get or create the singleton Governor instance."""
    global _governor_instance
    if _governor_instance is None:
        _governor_instance = Governor(total_budget=total_budget)
    return _governor_instance


def reset_governor() -> None:
    """Reset the singleton Governor instance."""
    global _governor_instance
    _governor_instance = None
