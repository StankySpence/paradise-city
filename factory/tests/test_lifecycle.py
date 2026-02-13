"""
Unit tests for Factory Lifecycle Orchestrator.

Tests the LifecycleOrchestrator, SpawnContext, and CompletionResult
that manage full agent lifecycle from spawn to completion.
"""

import json
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from factory.lifecycle import (
    CompletionResult,
    LifecycleOrchestrator,
    SpawnContext,
)


# =============================================================================
# SpawnContext Tests
# =============================================================================


class TestSpawnContext:
    """Tests for the SpawnContext dataclass."""

    def test_spawn_context_creation_minimal(self):
        """SpawnContext should be created with required fields."""
        ctx = SpawnContext(
            agent_id="agent-001",
            building="factory",
            ticket_id="TKT-001",
            ticket_description="Test task",
            priority="P2",
            charter_prompt="Charter content",
            briefing="Briefing content",
            memory_context="Memory content",
            shift_context="Shift content",
        )

        assert ctx.agent_id == "agent-001"
        assert ctx.building == "factory"
        assert ctx.ticket_id == "TKT-001"
        assert ctx.ticket_description == "Test task"
        assert ctx.priority == "P2"
        assert ctx.charter_prompt == "Charter content"
        assert ctx.briefing == "Briefing content"
        assert ctx.memory_context == "Memory content"
        assert ctx.shift_context == "Shift content"

    def test_spawn_context_default_fields(self):
        """SpawnContext should have default values for optional fields."""
        ctx = SpawnContext(
            agent_id="agent-002",
            building="testtrack",
            ticket_id="TKT-002",
            ticket_description="Test",
            priority="P1",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        assert ctx.working_memory == []
        assert ctx.working_memory_message == ""
        assert ctx._injected_memory_ids == []
        assert ctx.model == ""
        assert ctx.provider == ""
        assert ctx.tier == "balanced"

    def test_spawn_context_with_working_memory(self):
        """SpawnContext should handle working memory injection."""
        working_memory = [
            {"priority": "critical", "memory": "Pattern 1", "memory_id": "mem-1"},
        ]

        ctx = SpawnContext(
            agent_id="agent-003",
            building="factory",
            ticket_id="TKT-003",
            ticket_description="Test",
            priority="P0",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
            working_memory=working_memory,
            working_memory_message="System message",
            _injected_memory_ids=[{"id": "mem-1", "priority": "critical"}],
        )

        assert len(ctx.working_memory) == 1
        assert ctx.working_memory[0]["memory_id"] == "mem-1"
        assert ctx.working_memory_message == "System message"
        assert len(ctx._injected_memory_ids) == 1


# =============================================================================
# CompletionResult Tests
# =============================================================================


class TestCompletionResult:
    """Tests for the CompletionResult dataclass."""

    def test_completion_result_success(self):
        """CompletionResult should represent successful completion."""
        result = CompletionResult(
            agent_id="agent-001",
            ticket_id="TKT-001",
            building="factory",
            success=True,
            summary="Task completed successfully",
            duration_seconds=120.5,
            cost=0.15,
            tokens_in=1000,
            tokens_out=500,
            model="sonnet-4",
            provider="claude",
        )

        assert result.success is True
        assert result.summary == "Task completed successfully"
        assert result.error is None
        assert result.duration_seconds == 120.5
        assert result.cost == 0.15
        assert result.tokens_in == 1000
        assert result.tokens_out == 500
        assert result.model == "sonnet-4"
        assert result.provider == "claude"

    def test_completion_result_failure(self):
        """CompletionResult should represent failed completion."""
        result = CompletionResult(
            agent_id="agent-002",
            ticket_id="TKT-002",
            building="testtrack",
            success=False,
            summary="Task failed",
            error="Connection timeout",
            duration_seconds=30.0,
            cost=0.05,
        )

        assert result.success is False
        assert result.error == "Connection timeout"


# =============================================================================
# LifecycleOrchestrator Initialization Tests
# =============================================================================


class TestLifecycleOrchestratorInit:
    """Tests for LifecycleOrchestrator initialization."""

    def test_lifecycle_orchestrator_creation(self):
        """LifecycleOrchestrator should initialize with lazy imports."""
        orch = LifecycleOrchestrator()

        assert orch is not None
        assert orch._charter_loader is None
        assert orch._memory_context is None
        assert orch._shift_change is None
        assert orch._agent_registry is None
        assert orch._feedback_manager is None

    def test_lifecycle_orchestrator_shift_data(self):
        """LifecycleOrchestrator should initialize shift tracking data."""
        orch = LifecycleOrchestrator()

        assert "completed_tickets" in orch._shift_data
        assert "errors" in orch._shift_data
        assert "patterns" in orch._shift_data
        assert "started_at" in orch._shift_data
        assert isinstance(orch._shift_data["completed_tickets"], list)


# =============================================================================
# LifecycleOrchestrator prepare_spawn Tests
# =============================================================================


class TestLifecycleOrchestratorPrepareSpawn:
    """Tests for LifecycleOrchestrator.prepare_spawn()."""

    def test_prepare_spawn_basic(self):
        """prepare_spawn() should return SpawnContext with required fields."""
        orch = LifecycleOrchestrator()

        # Mock all lazy imports
        mock_registry = MagicMock()
        mock_registry.register.return_value = "agent-001"

        mock_charter_loader = MagicMock()
        mock_charter = MagicMock()
        mock_charter.building = "factory"
        mock_charter.purpose = "Build things"
        mock_charter.expertise = "Builder"
        mock_charter.version = "1.0"
        mock_charter.responsibilities = ["Build", "Test"]
        mock_charter.allowed_integrations = ["git", "npm"]
        mock_charter.allowed_tools = ["bash", "read"]
        mock_charter.anti_patterns = ["Don't use sudo"]
        mock_charter_loader.return_value = mock_charter

        mock_memory = (MagicMock(), MagicMock())
        mock_memory[0].return_value = []
        mock_memory[1].return_value = "Memory context"

        mock_shift = MagicMock()
        mock_shift.get_context_for_spawn.return_value = "Shift context"

        orch._agent_registry = mock_registry
        orch._charter_loader = mock_charter_loader
        orch._memory_context = mock_memory
        orch._shift_change = mock_shift

        ctx = orch.prepare_spawn(
            building="factory",
            ticket_id="TKT-001",
            ticket_description="Build feature",
            priority="P2",
        )

        assert isinstance(ctx, SpawnContext)
        assert ctx.agent_id == "agent-001"
        assert ctx.building == "factory"
        assert ctx.ticket_id == "TKT-001"
        assert ctx.ticket_description == "Build feature"
        assert ctx.priority == "P2"
        assert "FACTORY" in ctx.charter_prompt
        assert "Memory context" in ctx.memory_context
        assert "Shift context" in ctx.shift_context

    def test_prepare_spawn_with_briefing(self):
        """prepare_spawn() should include custom briefing."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_registry.register.return_value = "agent-002"

        mock_charter_loader = MagicMock()
        mock_charter = MagicMock()
        mock_charter.building = "testtrack"
        mock_charter.purpose = "Test"
        mock_charter.expertise = "Tester"
        mock_charter.version = "1.0"
        mock_charter.responsibilities = ["Test"]
        mock_charter.allowed_integrations = []
        mock_charter.allowed_tools = ["pytest"]
        mock_charter.anti_patterns = []
        mock_charter_loader.return_value = mock_charter

        mock_memory = (MagicMock(), MagicMock())
        mock_memory[0].return_value = []
        mock_memory[1].return_value = ""

        mock_shift = MagicMock()
        mock_shift.get_context_for_spawn.return_value = ""

        orch._agent_registry = mock_registry
        orch._charter_loader = mock_charter_loader
        orch._memory_context = mock_memory
        orch._shift_change = mock_shift

        ctx = orch.prepare_spawn(
            building="testtrack",
            ticket_id="TKT-002",
            ticket_description="Run tests",
            priority="P1",
            briefing="Custom briefing content",
        )

        assert ctx.briefing == "Custom briefing content"

    def test_prepare_spawn_with_memory_injection(self):
        """prepare_spawn() should inject working memory when available."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_registry.register.return_value = "agent-003"

        mock_charter_loader = MagicMock()
        mock_charter = MagicMock()
        mock_charter.building = "factory"
        mock_charter.purpose = "Build"
        mock_charter.expertise = "Builder"
        mock_charter.version = "1.0"
        mock_charter.responsibilities = []
        mock_charter.allowed_integrations = []
        mock_charter.allowed_tools = []
        mock_charter.anti_patterns = []
        mock_charter_loader.return_value = mock_charter

        mock_memory = (MagicMock(), MagicMock())
        mock_memory[0].return_value = []
        mock_memory[1].return_value = ""

        mock_shift = MagicMock()
        mock_shift.get_context_for_spawn.return_value = ""

        mock_query_builder = MagicMock()
        mock_search_result = MagicMock()
        mock_search_result.memory_id = "mem-1"
        mock_search_result.content = "Pattern content"
        mock_query_builder.query_for_ticket.return_value = [mock_search_result]

        mock_formatter = MagicMock()
        mock_brief = MagicMock()
        mock_brief.priority = "critical"
        mock_brief.memory = "Pattern content"
        mock_brief.memory_id = "mem-1"
        mock_brief.reason = "Relevant"
        mock_brief.confidence = 0.9
        mock_formatter.format_search_results.return_value = [mock_brief]
        mock_formatter.format_system_message.return_value = "System message"

        orch._agent_registry = mock_registry
        orch._charter_loader = mock_charter_loader
        orch._memory_context = mock_memory
        orch._shift_change = mock_shift
        orch._memory_query_builder = mock_query_builder
        orch._memory_formatter = mock_formatter

        ctx = orch.prepare_spawn(
            building="factory",
            ticket_id="TKT-003",
            ticket_description="Build with pattern",
            priority="P0",
        )

        assert len(ctx.working_memory) == 1
        assert ctx.working_memory[0]["memory_id"] == "mem-1"
        assert ctx.working_memory_message == "System message"
        assert len(ctx._injected_memory_ids) == 1


# =============================================================================
# LifecycleOrchestrator build_full_prompt Tests
# =============================================================================


class TestLifecycleOrchestratorBuildPrompt:
    """Tests for LifecycleOrchestrator.build_full_prompt()."""

    def test_build_full_prompt_basic(self):
        """build_full_prompt() should combine all context sections."""
        orch = LifecycleOrchestrator()

        ctx = SpawnContext(
            agent_id="agent-001",
            building="factory",
            ticket_id="TKT-001",
            ticket_description="Test",
            priority="P2",
            charter_prompt="# Charter\nContent",
            briefing="Briefing content",
            memory_context="Memory content",
            shift_context="Shift content",
        )

        prompt = orch.build_full_prompt(ctx)

        assert "# Charter" in prompt
        assert "Briefing content" in prompt
        assert "Memory content" in prompt
        assert "Shift content" in prompt

    def test_build_full_prompt_with_working_memory(self):
        """build_full_prompt() should use working memory message."""
        orch = LifecycleOrchestrator()

        ctx = SpawnContext(
            agent_id="agent-002",
            building="factory",
            ticket_id="TKT-002",
            ticket_description="Test",
            priority="P1",
            charter_prompt="# Charter",
            briefing="Briefing",
            memory_context="Old memory",
            shift_context="Shift",
            working_memory_message="Working memory message",
        )

        prompt = orch.build_full_prompt(ctx)

        assert "Working memory message" in prompt
        assert "Old memory" not in prompt

    def test_build_full_prompt_empty_sections(self):
        """build_full_prompt() should handle empty sections."""
        orch = LifecycleOrchestrator()

        ctx = SpawnContext(
            agent_id="agent-003",
            building="factory",
            ticket_id="TKT-003",
            ticket_description="Test",
            priority="P3",
            charter_prompt="# Charter",
            briefing="",
            memory_context="",
            shift_context="",
        )

        prompt = orch.build_full_prompt(ctx)

        assert "# Charter" in prompt


# =============================================================================
# LifecycleOrchestrator record_completion Tests
# =============================================================================


class TestLifecycleOrchestratorRecordCompletion:
    """Tests for LifecycleOrchestrator.record_completion()."""

    def test_record_completion_success(self):
        """record_completion() should handle successful completion."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_feedback = MagicMock()
        mock_shift = MagicMock()

        orch._agent_registry = mock_registry
        orch._feedback_manager = mock_feedback
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-001",
            building="factory",
            ticket_id="TKT-001",
            ticket_description="Build feature",
            priority="P2",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        with patch("controltower.grid.get_grid", return_value=None):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    result = orch.record_completion(
                        ctx=ctx,
                        success=True,
                        summary="Task completed",
                        duration_seconds=120.0,
                        cost=0.15,
                        tokens_in=1000,
                        tokens_out=500,
                        model="sonnet-4",
                        provider="claude",
                    )

        assert isinstance(result, CompletionResult)
        assert result.success is True
        assert result.summary == "Task completed"
        assert result.agent_id == "agent-001"
        assert result.cost == 0.15
        mock_registry.record_completion.assert_called_once_with("agent-001", True)

    def test_record_completion_failure(self):
        """record_completion() should handle failed completion."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_feedback = MagicMock()
        mock_shift = MagicMock()

        orch._agent_registry = mock_registry
        orch._feedback_manager = mock_feedback
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-002",
            building="testtrack",
            ticket_id="TKT-002",
            ticket_description="Run tests",
            priority="P1",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        with patch("controltower.grid.get_grid", return_value=None):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    result = orch.record_completion(
                        ctx=ctx,
                        success=False,
                        summary="Task failed",
                        error="Timeout error",
                        duration_seconds=30.0,
                        cost=0.05,
                    )

        assert result.success is False
        assert result.error == "Timeout error"
        mock_registry.record_completion.assert_called_once_with("agent-002", False)

    def test_record_completion_triggers_feedback(self):
        """record_completion() should call feedback.record_outcome()."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_feedback = MagicMock()
        mock_shift = MagicMock()

        orch._agent_registry = mock_registry
        orch._feedback_manager = mock_feedback
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-003",
            building="factory",
            ticket_id="TKT-003",
            ticket_description="Test",
            priority="P2",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
            model="sonnet-4",
            provider="claude",
            tier="balanced",
        )

        with patch("controltower.grid.get_grid", return_value=None):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    orch.record_completion(
                        ctx=ctx,
                        success=True,
                        summary="Done",
                        duration_seconds=60.0,
                        cost=0.10,
                    )

        mock_feedback.record_outcome.assert_called_once()
        call_kwargs = mock_feedback.record_outcome.call_args[1]
        assert call_kwargs["task_id"] == "TKT-003"
        assert call_kwargs["building"] == "factory"
        assert call_kwargs["success"] is True
        assert call_kwargs["cost"] == 0.10

    def test_record_completion_publishes_grid_event(self):
        """record_completion() should publish Grid completion event."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_shift = MagicMock()
        mock_grid = MagicMock()

        orch._agent_registry = mock_registry
        orch._feedback_manager = None
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-004",
            building="factory",
            ticket_id="TKT-004",
            ticket_description="Test",
            priority="P1",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        with patch("controltower.grid.get_grid", return_value=mock_grid):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    orch.record_completion(
                        ctx=ctx,
                        success=True,
                        summary="Done",
                        duration_seconds=90.0,
                    )

        mock_grid.publish_sync.assert_called_once()
        call_args = mock_grid.publish_sync.call_args[0]
        assert call_args[0] == "factory.ticket.completed"

    def test_record_completion_creates_shift_handoff(self):
        """record_completion() should create shift handoff."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_shift = MagicMock()

        orch._agent_registry = mock_registry
        orch._feedback_manager = None
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-005",
            building="factory",
            ticket_id="TKT-005",
            ticket_description="Test task",
            priority="P2",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        with patch("controltower.grid.get_grid", return_value=None):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    orch.record_completion(
                        ctx=ctx,
                        success=True,
                        summary="Completed successfully",
                        duration_seconds=45.0,
                    )

        mock_shift.create_handoff.assert_called_once()
        call_kwargs = mock_shift.create_handoff.call_args[1]
        assert call_kwargs["agent_id"] == "agent-005"
        assert call_kwargs["building"] == "factory"
        assert call_kwargs["current_task"] == "TKT-005"


# =============================================================================
# LifecycleOrchestrator get_shift_summary Tests
# =============================================================================


class TestLifecycleOrchestratorShiftSummary:
    """Tests for LifecycleOrchestrator.get_shift_summary()."""

    def test_get_shift_summary_structure(self):
        """get_shift_summary() should return dict with expected keys."""
        orch = LifecycleOrchestrator()

        summary = orch.get_shift_summary()

        assert isinstance(summary, dict)
        assert "completed_tickets" in summary
        assert "errors" in summary
        assert "patterns" in summary
        assert "started_at" in summary
        assert "ended_at" in summary

    def test_get_shift_summary_tracks_completions(self):
        """get_shift_summary() should include completed tickets."""
        orch = LifecycleOrchestrator()

        mock_registry = MagicMock()
        mock_shift = MagicMock()
        orch._agent_registry = mock_registry
        orch._shift_change = mock_shift

        ctx = SpawnContext(
            agent_id="agent-001",
            building="factory",
            ticket_id="TKT-001",
            ticket_description="Test",
            priority="P2",
            charter_prompt="Charter",
            briefing="Briefing",
            memory_context="Memory",
            shift_context="Shift",
        )

        with patch("controltower.grid.get_grid", return_value=None):
            with patch("memory.v2.Memory", side_effect=ImportError):
                with patch("infrastructure.trajectory.get_recorder", side_effect=ImportError):
                    orch.record_completion(
                        ctx=ctx,
                        success=True,
                        summary="Done",
                        duration_seconds=60.0,
                    )

        summary = orch.get_shift_summary()

        assert len(summary["completed_tickets"]) == 1
        assert summary["completed_tickets"][0]["ticket_id"] == "TKT-001"


# =============================================================================
# Run Tests
# =============================================================================


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
