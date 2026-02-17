"""Agent lifecycle orchestrator for Paradise City."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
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
    # Memory injection fields (GitHub #2)
    working_memory: list = field(default_factory=list)
    working_memory_message: str = ""
    _injected_memory_ids: list = field(default_factory=list)
    # Model/cost tracking
    model: str = ""
    provider: str = ""
    tier: str = "balanced"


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
    # Actual cost/token data from port response
    cost: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""
    provider: str = ""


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
        # Memory injection (GitHub #2)
        self._memory_query_builder = None
        self._memory_formatter = None
        self._metrics_collector = None
        # Shift tracking
        self._shift_data = {
            "completed_tickets": [],
            "errors": [],
            "patterns": [],
            "started_at": datetime.utcnow().isoformat(),
        }
        self._shifts_dir = Path.home() / ".autonomous/paradise-city/controltower/shifts"

    @property
    def charter_loader(self):
        if self._charter_loader is None:
            from immigration.charter import load_charter

            self._charter_loader = load_charter
        return self._charter_loader

    @property
    def memory_context(self):
        if self._memory_context is None:
            from infrastructure.memory_context import format_memory_context, load_memory_context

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

    @property
    def feedback(self):
        """Get Feedback manager for recording outcomes."""
        if self._feedback_manager is None:
            try:
                from controltower.feedback import Feedback

                self._feedback_manager = Feedback()
            except ImportError:
                self._feedback_manager = None
        return self._feedback_manager

    @property
    def memory_query_builder(self):
        """Get MemoryQueryBuilder for mid-workflow injection."""
        if self._memory_query_builder is None:
            try:
                from .memory_query import MemoryQueryBuilder

                self._memory_query_builder = MemoryQueryBuilder()
            except ImportError:
                self._memory_query_builder = None
        return self._memory_query_builder

    @property
    def memory_formatter(self):
        """Get WorkingMemoryFormatter for briefing injection."""
        if self._memory_formatter is None:
            try:
                from .memory_briefing import WorkingMemoryFormatter

                self._memory_formatter = WorkingMemoryFormatter()
            except ImportError:
                self._memory_formatter = None
        return self._memory_formatter

    @property
    def metrics_collector(self):
        """Get MetricsCollector for observability."""
        if self._metrics_collector is None:
            try:
                from .memory_metrics import get_metrics_collector

                self._metrics_collector = get_metrics_collector()
            except ImportError:
                self._metrics_collector = None
        return self._metrics_collector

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

        # Memory injection (GitHub #2)
        working_memory = []
        working_memory_message = ""
        injected_memory_ids = []

        if self.memory_query_builder and self.memory_formatter:
            start_time = time.time()
            try:
                # Build ticket context for memory query
                ticket_context = {
                    "description": ticket_description,
                    "building": building,
                    "station": building,  # Building acts as station
                    "priority": priority,
                }

                # Query memory for relevant patterns
                search_results = self.memory_query_builder.query_for_ticket(
                    ticket_context, limit=10
                )

                if search_results:
                    # Format for briefing
                    briefs = self.memory_formatter.format_search_results(
                        search_results, station=building
                    )

                    # Store in working memory
                    working_memory = [
                        {
                            "priority": b.priority,
                            "memory": b.memory,
                            "memory_id": b.memory_id,
                            "reason": b.reason,
                            "confidence": b.confidence,
                        }
                        for b in briefs
                    ]

                    # Create system message
                    working_memory_message = self.memory_formatter.format_system_message(briefs)

                    # Store IDs for reinforcement
                    injected_memory_ids = [
                        {"id": b.memory_id, "priority": b.priority} for b in briefs
                    ]

                    # Record metrics
                    if self.metrics_collector:
                        latency = (time.time() - start_time) * 1000
                        self.metrics_collector.record_query(latency, True, len(search_results))
                        critical_count = sum(1 for b in briefs if b.priority == "critical")
                        self.metrics_collector.record_injection(len(briefs), critical_count)

            except Exception:
                # Record failed query
                if self.metrics_collector:
                    latency = (time.time() - start_time) * 1000
                    self.metrics_collector.record_query(latency, False)
                # Graceful degradation - continue without memory
                pass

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
            working_memory=working_memory,
            working_memory_message=working_memory_message,
            _injected_memory_ids=injected_memory_ids,
        )

    def _build_charter_prompt(
        self,
        charter,
        ticket_id: str,
        description: str,
        priority: str,
    ) -> str:
        """Build charter-injected system prompt."""
        responsibilities = (
            "\n".join(f"- {r}" for r in charter.responsibilities) or "- Execute assigned tasks"
        )
        integrations = ", ".join(charter.allowed_integrations) or "None specified"
        tools = "\n".join(f"- {t}" for t in charter.allowed_tools) or "- Standard tools"
        anti_patterns = (
            "\n".join(f"- DO NOT: {p}" for p in charter.anti_patterns) or "- None specified"
        )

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

        # Working memory from mid-workflow injection (GitHub #2)
        if ctx.working_memory_message:
            sections.append(ctx.working_memory_message)
        elif ctx.memory_context and ctx.memory_context != "No relevant memories.":
            # Fallback to static memory context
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
        cost: float = 0.0,
        tokens_in: int = 0,
        tokens_out: int = 0,
        model: str = "",
        provider: str = "",
    ) -> CompletionResult:
        """
        Record agent completion with feedback and learning.

        Args:
            ctx: The spawn context for this agent
            success: Whether the task succeeded
            summary: Summary of what was accomplished
            error: Error message if failed
            duration_seconds: How long the task took
            cost: Actual cost in USD from port response
            tokens_in: Input tokens consumed
            tokens_out: Output tokens generated
            model: Model used (e.g. "sonnet-4", "nemotron-3-nano")
            provider: Provider used (e.g. "claude", "ollama", "gemini")

        Returns:
            CompletionResult with recorded data
        """
        # Use actual model/provider from args, fall back to spawn context, then defaults
        actual_model = model or ctx.model or "unknown"
        actual_provider = provider or ctx.provider or "unknown"
        actual_tier = ctx.tier or "balanced"

        # Record to agent registry
        self.agent_registry.record_completion(ctx.agent_id, success)

        # Record to Feedback for routing optimization
        if self.feedback:
            try:
                self.feedback.record_outcome(
                    task_id=ctx.ticket_id,
                    building=ctx.building,
                    task_type="ticket",
                    model=actual_model,
                    provider=actual_provider,
                    tier=actual_tier,
                    success=success,
                    cost=cost,
                    duration_seconds=duration_seconds,
                    error=error,
                )
            except Exception:
                pass  # Graceful degradation

        # Publish completion event to Grid for Trust updates
        try:
            from controltower.grid import get_grid

            grid = get_grid()
            if grid:
                grid.publish_sync(
                    "factory.ticket.completed",
                    {
                        "ticket_id": ctx.ticket_id,
                        "agent_id": ctx.agent_id,
                        "building": ctx.building,
                        "success": success,
                        "duration_seconds": duration_seconds,
                        "error": error,
                    },
                    source="factory",
                )
        except Exception:
            pass  # Graceful degradation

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
                    },
                )
            else:
                memory.add(
                    content=f"Failed {ctx.ticket_id}: {error or 'Unknown error'}",
                    metadata={
                        "building": ctx.building,
                        "type": "pitfall",
                        "status": "error",
                        "agent_id": ctx.agent_id,
                    },
                )

            # Reinforce memories that were injected (GitHub #2)
            if ctx._injected_memory_ids:
                self._reinforce_memories(memory, ctx._injected_memory_ids, success)

        except ImportError:
            pass  # Memory not available

        # Capture trajectory narrative for execution storytelling
        self._capture_trajectory(ctx, success, summary, error, duration_seconds)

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

        # Update shift data for factory-level shift tracking
        self._update_shift_data(ctx, success, summary, error)

        return CompletionResult(
            agent_id=ctx.agent_id,
            ticket_id=ctx.ticket_id,
            building=ctx.building,
            success=success,
            summary=summary,
            error=error,
            duration_seconds=duration_seconds,
            cost=cost,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            model=actual_model,
            provider=actual_provider,
        )

    def _reinforce_memories(self, memory, injected_ids: list, success: bool):
        """
        Reinforce injected memories based on outcome (GitHub #2).

        FSRS-6 ratings:
        - 1 = Again (failed to help)
        - 2 = Hard (somewhat helpful)
        - 3 = Good (helpful)
        - 4 = Easy (very helpful)

        If task succeeded, we rate critical memories as "Good" (3),
        others as "Hard" (2). If task failed, we rate all as "Hard" (2)
        to slightly reinforce without boosting.
        """
        for mem_info in injected_ids:
            memory_id = mem_info.get("id")
            priority = mem_info.get("priority", "low")

            if not memory_id:
                continue

            try:
                if success:
                    # Success: critical=Good, others=Hard
                    rating = 3 if priority == "critical" else 2
                else:
                    # Failure: everything gets Hard (mild reinforcement)
                    rating = 2

                memory.review(memory_id, rating)

                # Record metric
                if self.metrics_collector:
                    self.metrics_collector.record_reinforcement(rating)

            except Exception:
                # Skip if memory doesn't exist or review fails
                pass

    def _capture_trajectory(
        self,
        ctx: SpawnContext,
        success: bool,
        summary: str,
        error: Optional[str],
        duration_seconds: float,
    ):
        """
        Capture trajectory narrative for execution storytelling.

        Records HOW work was done, not just WHAT was learned.
        Stored in ~/.autonomous/paradise-city/trajectories/
        """
        try:
            from infrastructure.trajectory import get_recorder

            recorder = get_recorder()

            # Start trajectory for this ticket
            traj_id = recorder.start(ticket_id=ctx.ticket_id)

            # Add execution chapter with summary as main event
            recorder.add_chapter(traj_id, "Execution")
            recorder.add_event(
                traj_id,
                action="complete" if success else "fail",
                description=summary or "Task executed",
                outcome="success" if success else error,
                confidence=1.0 if success else 0.5,
            )

            # Extract key learnings
            key_learnings = []
            if success and summary:
                key_learnings.append(f"Completed: {summary[:200]}")
            if error:
                key_learnings.append(f"Issue: {error[:200]}")

            # Complete trajectory with retrospective
            retrospective = (
                f"Task {'succeeded' if success else 'failed'} in {duration_seconds:.1f}s. "
                f"Building: {ctx.building}. Agent: {ctx.agent_id}."
            )
            recorder.complete(
                traj_id,
                retrospective=retrospective,
                key_learnings=key_learnings,
                confidence=1.0 if success else 0.5,
            )

        except ImportError:
            pass  # Trajectory module not available
        except Exception:
            pass  # Graceful degradation - don't fail ticket on trajectory error

    def _update_shift_data(
        self,
        ctx: SpawnContext,
        success: bool,
        summary: str,
        error: Optional[str],
    ):
        """
        Update shift data with completed ticket information.

        Args:
            ctx: Spawn context for the ticket
            success: Whether the ticket succeeded
            summary: Summary of what was accomplished
            error: Error message if failed
        """
        ticket_info = {
            "ticket_id": ctx.ticket_id,
            "building": ctx.building,
            "success": success,
            "summary": summary,
            "timestamp": datetime.utcnow().isoformat(),
        }

        self._shift_data["completed_tickets"].append(ticket_info)

        # Track errors
        if error:
            self._shift_data["errors"].append(
                {
                    "ticket_id": ctx.ticket_id,
                    "error": error,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        # Detect patterns: repeated successes/failures in same building
        building_completions = [
            t for t in self._shift_data["completed_tickets"] if t["building"] == ctx.building
        ]

        if len(building_completions) >= 3:
            successes = sum(1 for t in building_completions if t["success"])
            if successes == len(building_completions):
                pattern = f"{ctx.building}: All {len(building_completions)} tickets succeeded"
                if pattern not in self._shift_data["patterns"]:
                    self._shift_data["patterns"].append(pattern)
            elif successes == 0:
                pattern = f"{ctx.building}: All {len(building_completions)} tickets failed"
                if pattern not in self._shift_data["patterns"]:
                    self._shift_data["patterns"].append(pattern)

    def get_shift_summary(self) -> dict:
        """
        Get structured shift handoff summary.

        Returns structured data for shift handoff containing:
        - completed_tickets: List of ticket records
        - errors: List of errors encountered
        - patterns: Detected patterns during shift
        - started_at: Shift start timestamp
        - ended_at: Current timestamp

        Returns:
            dict: Structured shift summary
        """
        summary = {
            "completed_tickets": self._shift_data["completed_tickets"],
            "errors": self._shift_data["errors"],
            "patterns": self._shift_data["patterns"],
            "started_at": self._shift_data["started_at"],
            "ended_at": datetime.utcnow().isoformat(),
        }

        # Store shift data to disk
        try:
            self._shifts_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            shift_file = self._shifts_dir / f"shift_{timestamp}.json"

            with open(shift_file, "w") as f:
                json.dump(summary, f, indent=2)
        except Exception:
            # Graceful degradation - return summary even if file write fails
            pass

        return summary
