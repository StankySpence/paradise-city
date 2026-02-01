#!/usr/bin/env python3
"""
Swarm Display - Progress visualization for swarm execution.

Shows provider indicators and real-time status updates.

Moved from Academy to Immigration as part of the building reorganization.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# Import swarm types
try:
    from immigration.swarm_engine import AgentStatus, SwarmAgent, SwarmResult
except ImportError:
    # Fallback types for standalone usage
    from enum import Enum

    class AgentStatus(Enum):
        PENDING = "pending"
        RUNNING = "running"
        COMPLETED = "completed"
        FAILED = "failed"
        TIMEOUT = "timeout"

    @dataclass
    class SwarmAgent:
        agent_id: str
        provider: str
        model: str
        mode_id: int
        role: str
        focus: str
        status: AgentStatus = AgentStatus.PENDING

    @dataclass
    class SwarmResult:
        swarm_id: str
        profile: str
        agents: list


# Provider icons (text-based for compatibility)
PROVIDER_ICONS = {
    "claude": "[C]",
    "gemini": "[G]",
    "ollama": "[O]",
    "antigrav": "[A]",
}

# Status icons (text-based for compatibility)
STATUS_ICONS = {
    AgentStatus.PENDING: "[.]",
    AgentStatus.RUNNING: "[~]",
    AgentStatus.COMPLETED: "[+]",
    AgentStatus.FAILED: "[X]",
    AgentStatus.TIMEOUT: "[T]",
}


def get_provider_icon(provider: str) -> str:
    """Get icon for a provider."""
    return PROVIDER_ICONS.get(provider.lower(), "[?]")


def get_status_icon(status: AgentStatus) -> str:
    """Get icon for a status."""
    return STATUS_ICONS.get(status, "[?]")


def render_agent_line(agent: SwarmAgent, show_focus: bool = False) -> str:
    """
    Render a single agent status line.

    Args:
        agent: The agent to render
        show_focus: Include focus description

    Returns:
        Formatted string
    """
    provider_icon = get_provider_icon(agent.provider)
    status_icon = get_status_icon(agent.status)

    line = f"{status_icon} {provider_icon} {agent.role} ({agent.provider}/{agent.model})"

    if show_focus and agent.focus:
        line += f"\n     -- {agent.focus}"

    return line


def render_progress(
    agents: list[SwarmAgent],
    show_focus: bool = True,
) -> str:
    """
    Render progress for all agents.

    Args:
        agents: List of agents
        show_focus: Show focus descriptions

    Returns:
        Formatted progress string
    """
    lines = ["## Swarm Progress\n"]

    # Group by provider
    by_provider: dict[str, list[SwarmAgent]] = {}
    for agent in agents:
        by_provider.setdefault(agent.provider, []).append(agent)

    for provider, provider_agents in by_provider.items():
        icon = get_provider_icon(provider)
        lines.append(f"\n### {icon} {provider.title()}\n")

        for agent in provider_agents:
            lines.append(render_agent_line(agent, show_focus))
            lines.append("")

    # Summary
    completed = sum(1 for a in agents if a.status == AgentStatus.COMPLETED)
    failed = sum(1 for a in agents if a.status in (AgentStatus.FAILED, AgentStatus.TIMEOUT))
    running = sum(1 for a in agents if a.status == AgentStatus.RUNNING)
    pending = sum(1 for a in agents if a.status == AgentStatus.PENDING)

    lines.append("\n### Summary\n")
    lines.append(f"[+] Completed: {completed}")
    lines.append(f"[~] Running: {running}")
    lines.append(f"[.] Pending: {pending}")
    lines.append(f"[X] Failed/Timeout: {failed}")

    return "\n".join(lines)


def render_result(result: SwarmResult) -> str:
    """
    Render a complete swarm result.

    Args:
        result: SwarmResult to render

    Returns:
        Formatted result string
    """
    lines = [
        f"# Swarm Result: {result.swarm_id}",
        f"**Profile:** {result.profile}",
        "",
    ]

    # Add agent progress
    lines.append(render_progress(result.agents, show_focus=False))

    # Add synthesis if available
    if hasattr(result, 'synthesis') and result.synthesis:
        lines.append("\n## Synthesis\n")
        lines.append(result.synthesis)

    # Add consensus if available
    if hasattr(result, 'consensus') and result.consensus:
        lines.append("\n## Consensus\n")
        for key, value in result.consensus.items():
            lines.append(f"- **{key}:** {value}")

    return "\n".join(lines)


def render_compact(agents: list[SwarmAgent]) -> str:
    """
    Render a compact single-line status.

    Args:
        agents: List of agents

    Returns:
        Compact status string
    """
    parts = []

    for agent in agents:
        provider_icon = get_provider_icon(agent.provider)
        status_icon = get_status_icon(agent.status)
        parts.append(f"{provider_icon}{status_icon}")

    return " ".join(parts)


def render_progress_bar(
    completed: int,
    total: int,
    width: int = 20,
) -> str:
    """
    Render a progress bar.

    Args:
        completed: Number completed
        total: Total count
        width: Bar width in characters

    Returns:
        Progress bar string
    """
    if total == 0:
        return "[" + "?" * width + "]"

    filled = int(width * completed / total)
    empty = width - filled

    bar = "#" * filled + "-" * empty
    percent = int(100 * completed / total)

    return f"[{bar}] {percent}%"


class SwarmProgressTracker:
    """
    Tracks and displays swarm progress over time.

    Useful for CLI progress updates.
    """

    def __init__(self, agents: list[SwarmAgent]):
        """Initialize tracker with agents."""
        self.agents = agents
        self.started_at = datetime.now()
        self._last_render: Optional[str] = None

    def update(self, agent_id: str, status: AgentStatus) -> None:
        """Update agent status."""
        for agent in self.agents:
            if agent.agent_id == agent_id:
                agent.status = status
                break

    def render(self, compact: bool = False) -> str:
        """Render current progress."""
        if compact:
            return render_compact(self.agents)
        return render_progress(self.agents, show_focus=False)

    def has_changed(self) -> bool:
        """Check if display has changed since last render."""
        current = self.render(compact=True)
        changed = current != self._last_render
        self._last_render = current
        return changed

    @property
    def is_complete(self) -> bool:
        """Check if all agents are done."""
        return all(
            a.status in (AgentStatus.COMPLETED, AgentStatus.FAILED, AgentStatus.TIMEOUT)
            for a in self.agents
        )

    @property
    def success_count(self) -> int:
        """Get count of successful agents."""
        return sum(1 for a in self.agents if a.status == AgentStatus.COMPLETED)


if __name__ == "__main__":
    # Demo
    from immigration.swarm_engine import AgentStatus, SwarmEngine

    engine = SwarmEngine()

    # Create sample agents
    _, agents = engine.create_swarm("audit", {"task": "Review authentication"})

    # Simulate different statuses
    if agents:
        agents[0].status = AgentStatus.COMPLETED
        if len(agents) > 1:
            agents[1].status = AgentStatus.RUNNING
        if len(agents) > 2:
            agents[2].status = AgentStatus.FAILED
        if len(agents) > 3:
            agents[3].status = AgentStatus.PENDING

    print(render_progress(agents))
    print("\n---")
    print("Compact:", render_compact(agents))
    print("Progress:", render_progress_bar(1, len(agents)))
