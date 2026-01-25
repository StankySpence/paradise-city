"""
Paradise Infrastructure - City-Wide Visibility & Briefings

Infrastructure provides dispatch boards, briefing assembly, tool discovery,
and resource contention handling.

Usage:
    from infrastructure import DispatchBoard, BriefingAssembler
    from infrastructure import ToolRegistry, ToolWatcher  # Gap 9.1
    from infrastructure import ToolLock, ContentionMonitor  # Gaps 4.1, 4.2

    board = DispatchBoard()
    status = board.status()

    briefing = BriefingAssembler()
    context = briefing.assemble(agent_type="researcher", max_tokens=500)

    # Tool discovery
    registry = ToolRegistry()
    tools = registry.find_by_capability("code_search")
"""

from .dispatch import DispatchBoard, WorkItem
from .briefing import BriefingAssembler, Briefing, BriefingPacket
from .tool_contention import ToolLock, ToolQueue, ContentionMonitor, ContentionPolicy
from .tool_discovery import (
    ToolRegistry,
    ToolWatcher,
    ToolCapability,
    ToolStatus,
    ToolCategory,
    get_tool_registry,
    get_tool_watcher,
)

__version__ = "0.2.0"
__all__ = [
    "DispatchBoard",
    "WorkItem",
    "BriefingAssembler",
    "Briefing",  # Alias for BriefingAssembler
    "BriefingPacket",
    # Gap 4.1, 4.2: Tool contention
    "ToolLock",
    "ToolQueue",
    "ContentionMonitor",
    "ContentionPolicy",
    # Gap 9.1: Tool discovery
    "ToolRegistry",
    "ToolWatcher",
    "ToolCapability",
    "ToolStatus",
    "ToolCategory",
    "get_tool_registry",
    "get_tool_watcher",
]
