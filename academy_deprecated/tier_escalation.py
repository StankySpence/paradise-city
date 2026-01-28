"""Backwards-compat shim - redirects to customs.tier_escalation

This module exists for backwards compatibility only.
All tier escalation code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.tier_escalation import Escalator
    NEW: from customs.tier_escalation import Escalator
"""

# Re-export everything from customs.tier_escalation for backwards compatibility
from customs.tier_escalation import *  # noqa: F401, F403
from customs.tier_escalation import (
    EscalationResult,
    Escalator,
    get_escalator,
    reset_escalator,
)

__all__ = [
    "EscalationResult",
    "Escalator",
    "get_escalator",
    "reset_escalator",
]
