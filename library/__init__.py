"""
Paradise Library - Research Workflow Building

The Library handles systematic research: question -> research -> notes -> synthesis.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_library import Library, ResearchQuery

    lib = Library()
    results = lib.research("best practices for credential management")
    notes = lib.notes(query="auth")
"""

from .library import Library, ResearchProject, ResearchStatus

__version__ = "0.1.0"
__all__ = [
    "Library",
    "ResearchProject",
    "ResearchStatus",
]
