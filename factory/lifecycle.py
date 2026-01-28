"""Agent lifecycle orchestrator for Paradise City."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

@dataclass
class SpawnContext:
    """Complete context for agent spawn."""
    agent_id: str
    building: str
    ticket_id: str
    ticket_description: str
    priority: str
    charter_prompt: str
    briefing: str
    memory_context: str
    shift_context: str

@dataclass
class CompletionResult:
    """Result of agent completion."""
    agent_id: str
    ticket_id: str
    building: str
    success: bool
    summary: str
    error: Optional[str] = None
    duration_seconds: float = 0.0

class LifecycleOrchestrator:
    """
    Orchestrate full agent lifecycle:
    1. Spawn: charter + briefing + memory + shift context
    2. Execute: agent runs with full context
    3. Complete: feedback + learning + cleanup
    """

    def __init__(self):
        # Lazy imports to avoid circular dependencies
        self._charter_loader = None
        self._memory_context = None
        self._shift_change = None
        self._agent_registry = None
        self._feedback_manager = None

    @property
    def charter_loader(self):
        if self._charter_loader is None:
            from immigration.charter import load_charter
            self._charter_loader = load_charter
        return self._charter_loader

    @property
    def memory_context(self):
        if self._memory_context is None:
            from infrastructure.memory_context import load_memory_context, format_memory_context
            self._memory_context = (load_memory_context, format_memory_context)
        return self._memory_context

    @property
    def shift_change(self):
        if self._shift_change is None:
            from infrastructure.shift_change import ShiftChange
            self._shift_change = ShiftChange()
        return self._shift_change

    @property
    def agent_registry(self):
        if self._agent_registry is None:
            from immigration.agent_registry import AgentRegistry
            self._agent_registry = AgentRegistry()
        return self._agent_registry

    def prepare_spawn(
        self,
        building: str,
        ticket_id: str,
        ticket_description: str,
        priority: str = "P2",
        briefing: str = "",
    ) -> SpawnContext:
        """
        Prepare complete context for agent spawn.

        Args:
            building: Building for the agent
            ticket_id: Ticket being worked on
            ticket_description: Task description
            priority: Task priority
            briefing: Optional pre-spawn briefing

        Returns:
            SpawnContext with all necessary context
        """
        # Register agent
        agent_id = self.agent_registry.register(building)

        # Load charter
        charter = self.charter_loader(building)
        charter_prompt = self._build_charter_prompt(
            charter, ticket_id, ticket_description, priority
        )

        # Load memory context
        load_memory, format_memory = self.memory_context
        memory_ctx = load_memory(building, ticket_description)
        memory_formatted = format_memory(memory_ctx)

        # Load shift context
        shift_ctx = self.shift_change.get_context_for_spawn(building)

        return SpawnContext(
            agent_id=agent_id,
            building=building,
            ticket_id=ticket_id,
            ticket_description=ticket_description,
            priority=priority,
            charter_prompt=charter_prompt,
            briefing=briefing or "Standard briefing",
            memory_context=memory_formatted,
            shift_context=shift_ctx,
        )

    def _build_charter_prompt(
        self,
        charter,
        ticket_id: str,
        description: str,
        priority: str,
    ) -> str:
        """Build charter-injected system prompt."""
        responsibilities = "\n".join(f"- {r}" for r in charter.responsibilities) or "- Execute assigned tasks"
        integrations = ", ".join(charter.allowed_integrations) or "None specified"
        tools = "\n".join(f"- {t}" for t in charter.allowed_tools) or "- Standard tools"
        anti_patterns = "\n".join(f"- DO NOT: {p}" for p in charter.anti_patterns) or "- None specified"

        return f"""# {charter.building.upper()} SPECIALIST AGENT

## Your Identity
**Building:** {charter.building}
**Purpose:** {charter.purpose}
**Expertise:** {charter.expertise}
**Charter Version:** {charter.version}

## Your Responsibilities
{responsibilities}

## Allowed Integrations
{integrations}

## Available Tools
{tools}

## FORBIDDEN (Anti-Patterns)
{anti_patterns}

## Current Task
**Ticket:** {ticket_id}
**Priority:** {priority}

### Description
{description}

Execute as a skilled {charter.building} specialist. Follow your charter strictly.
"""

    def build_full_prompt(self, ctx: SpawnContext) -> str:
        """Build the complete agent prompt from spawn context."""
        sections = [ctx.charter_prompt]

        if ctx.briefing:
            sections.append(f"## Pre-Work Briefing\n{ctx.briefing}")

        if ctx.memory_context and ctx.memory_context != "No relevant memories.":
            sections.append(f"## Relevant Memory\n{ctx.memory_context}")

        if ctx.shift_context:
            sections.append(f"## Previous Shift Context\n{ctx.shift_context}")

        return "\n\n".join(sections)

    def record_completion(
        self,
        ctx: SpawnContext,
        success: bool,
        summary: str,
        error: Optional[str] = None,
        duration_seconds: float = 0.0,
    ) -> CompletionResult:
        """
        Record agent completion with feedback and learning.

        Args:
            ctx: The spawn context for this agent
            success: Whether the task succeeded
            summary: Summary of what was accomplished
            error: Error message if failed
            duration_seconds: How long the task took

        Returns:
            CompletionResult with recorded data
        """
        # Record to agent registry
        self.agent_registry.record_completion(ctx.agent_id, success)

        # Record to memory
        try:
            from memory.v2 import Memory
            memory = Memory()

            if success:
                memory.add(
                    content=f"Completed {ctx.ticket_id}: {summary}",
                    metadata={
                        "building": ctx.building,
                        "type": "pattern",
                        "status": "success",
                        "agent_id": ctx.agent_id,
                    }
                )
            else:
                memory.add(
                    content=f"Failed {ctx.ticket_id}: {error or 'Unknown error'}",
                    metadata={
                        "building": ctx.building,
                        "type": "pitfall",
                        "status": "error",
                        "agent_id": ctx.agent_id,
                    }
                )
        except ImportError:
            pass  # Memory not available

        # Create shift handoff if there's notable progress
        if summary:
            self.shift_change.create_handoff(
                agent_id=ctx.agent_id,
                building=ctx.building,
                current_task=ctx.ticket_id,
                progress_summary=summary,
                blockers=[error] if error else [],
                next_steps=[],
                context_notes=f"Priority: {ctx.priority}",
            )

        return CompletionResult(
            agent_id=ctx.agent_id,
            ticket_id=ctx.ticket_id,
            building=ctx.building,
            success=success,
            summary=summary,
            error=error,
            duration_seconds=duration_seconds,
        )
