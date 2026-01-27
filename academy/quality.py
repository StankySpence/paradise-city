"""Backwards-compat shim - redirects to customs.quality

This module exists for backwards compatibility only.
All quality checking code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.quality import check_quality, should_escalate
    NEW: from customs.quality import check_quality, should_escalate
"""

# Re-export everything from customs.quality for backwards compatibility
from customs.quality import *  # noqa: F401, F403
from customs.quality import (
    QualityResult,
    QualityChecker,
    QualityDimension,
    check_quality,
    should_escalate,
)

__all__ = [
    "QualityResult",
    "QualityChecker",
    "QualityDimension",
    "check_quality",
    "should_escalate",
]
