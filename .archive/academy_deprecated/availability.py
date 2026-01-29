"""Backwards-compat shim - redirects to customs.availability

This module exists for backwards compatibility only.
All availability checking code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.availability import is_model_available
    NEW: from customs.availability import is_model_available
"""

# Re-export everything from customs.availability for backwards compatibility
from customs.availability import *  # noqa: F401, F403
from customs.availability import (
    AvailabilityResult,
    AvailabilityChecker,
    is_model_available,
    check_availability,
    get_checker,
    reset_checker,
)

__all__ = [
    "AvailabilityResult",
    "AvailabilityChecker",
    "is_model_available",
    "check_availability",
    "get_checker",
    "reset_checker",
]
