"""
Governor Building - Resource Allocation & Budget Management.

The Governor implements the "dam model" for intelligent resource allocation:
- Budget pool with per-building quotas
- Dynamic gate opening/closing based on pressure
- Graceful degradation (never leave code broken)
- Pre-phase feasibility checks
"""

from .governor import Governor, BudgetState, ResourceGate
from .checkpoint import Checkpoint, CheckpointManager

__all__ = [
    "Governor",
    "BudgetState",
    "ResourceGate",
    "Checkpoint",
    "CheckpointManager",
]
