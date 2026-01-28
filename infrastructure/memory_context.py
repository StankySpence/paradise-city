"""Load relevant memories for agent context."""
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class MemoryContext:
    """Memory context for agent tasks."""
    patterns: list[str] = field(default_factory=list)     # Past successful patterns
    pitfalls: list[str] = field(default_factory=list)     # Known issues to avoid
    solutions: list[str] = field(default_factory=list)    # Related solutions
    recent_learnings: list[str] = field(default_factory=list)

def load_memory_context(
    building: str,
    task_description: str,
    limit: int = 5
) -> MemoryContext:
    """
    Load relevant memories for an agent task.

    Args:
        building: Building name (e.g., "factory")
        task_description: Description of the task
        limit: Max memories per category

    Returns:
        MemoryContext with relevant memories
    """
    try:
        from memory.v2 import Memory
        memory = Memory()
    except ImportError:
        # Memory v2 not available, return empty context
        return MemoryContext()

    try:
        # Search for successful patterns
        patterns = memory.search(
            query=f"{building} successful pattern",
            limit=limit
        )

        # Search for pitfalls
        pitfalls = memory.search(
            query=f"{building} mistake error pitfall",
            limit=limit
        )

        # Search for related solutions
        solutions = memory.search(
            query=task_description,
            limit=limit
        )

        # Get recent learnings
        recent = memory.search(
            query=building,
            limit=limit
        )

        return MemoryContext(
            patterns=[m.get("content", "") for m in patterns] if patterns else [],
            pitfalls=[m.get("content", "") for m in pitfalls] if pitfalls else [],
            solutions=[m.get("content", "") for m in solutions] if solutions else [],
            recent_learnings=[m.get("content", "") for m in recent] if recent else [],
        )
    except Exception:
        # Graceful degradation on any memory error
        return MemoryContext()

def format_memory_context(ctx: MemoryContext) -> str:
    """Format memory context for prompt injection."""
    sections = []

    if ctx.patterns:
        sections.append("### Successful Patterns\n" + "\n".join(f"- {p}" for p in ctx.patterns))

    if ctx.pitfalls:
        sections.append("### Known Pitfalls\n" + "\n".join(f"- {p}" for p in ctx.pitfalls))

    if ctx.solutions:
        sections.append("### Related Solutions\n" + "\n".join(f"- {s}" for s in ctx.solutions))

    if ctx.recent_learnings:
        sections.append("### Recent Learnings\n" + "\n".join(f"- {l}" for l in ctx.recent_learnings))

    return "\n\n".join(sections) if sections else "No relevant memories."
