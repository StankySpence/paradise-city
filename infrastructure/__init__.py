"""
Paradise Infrastructure - City-Wide Visibility & Briefings

Infrastructure provides dispatch boards and agent briefing assembly.
Can be used standalone or as part of Paradise City.

Usage:
    from paradise_infrastructure import DispatchBoard, BriefingAssembler

    board = DispatchBoard()
    status = board.status()

    briefing = BriefingAssembler()
    context = briefing.assemble(agent_type="researcher", max_tokens=500)
"""

from .dispatch import DispatchBoard, WorkItem
from .briefing import BriefingAssembler

__version__ = "0.1.0"
__all__ = [
    "DispatchBoard",
    "WorkItem",
    "BriefingAssembler",
]
