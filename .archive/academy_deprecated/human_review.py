"""Backwards-compat shim - redirects to customs.human_review

This module exists for backwards compatibility only.
All human review code has been moved to the customs/ building.

Please update your imports:
    OLD: from academy.human_review import review_for_human
    NEW: from customs.human_review import review_for_human
"""

# Re-export everything from customs.human_review for backwards compatibility
from customs.human_review import *  # noqa: F401, F403
from customs.human_review import (
    ReviewResult,
    HumanReviewer,
    review_for_human,
    is_human_facing,
    get_reviewer,
    reset_reviewer,
)

__all__ = [
    "ReviewResult",
    "HumanReviewer",
    "review_for_human",
    "is_human_facing",
    "get_reviewer",
    "reset_reviewer",
]
