"""
Tests for factory daemon memory review and reflection integration.

Validates:
- Memory review runs every tick and processes due items
- Reflection triggers at correct interval with enough due memories
- Reflection skipped when insufficient context
- Both operations handle import failures gracefully
"""

import asyncio
import importlib.util
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent


def _run(coro):
    """Run async coroutine synchronously."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ---------------------------------------------------------------------------
# Mock imports — daemon.py pulls in core.schemas, factory.*, controltower.*
# which all use Python 3.10+ syntax. Mock the entire chain.
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _mock_daemon_imports():
    """Prevent import cascades from packages using Python 3.10+ syntax."""
    mock_schemas = MagicMock()
    mock_schemas.DirectivePayload = MagicMock()

    mocks = {
        "core": MagicMock(),
        "core.schemas": mock_schemas,
        "core.security": MagicMock(),
        "controltower": MagicMock(),
        "controltower.registry": MagicMock(),
        "controltower.escalation": MagicMock(),
        "controltower.trust": MagicMock(),
        "controltower.reflection": MagicMock(),
        "controltower.governor": MagicMock(),
        "controltower.governor.governor": MagicMock(),
        "controltower.grid": MagicMock(),
        "factory.dashboard": MagicMock(),
        "factory.heartbeat": MagicMock(),
        "factory.heat": MagicMock(),
        "factory.orchestrator": MagicMock(),
        "factory.passes": MagicMock(),
        "memory": MagicMock(),
        "memory.v2": MagicMock(),
    }

    # Set up orchestrator constants
    mocks["factory.orchestrator"].PLATES_DIR = Path("/tmp/test-plates")
    mocks["factory.orchestrator"].TICKETS_DIR = Path("/tmp/test-tickets")
    mocks["factory.orchestrator"].Ticket = MagicMock()
    mocks["factory.orchestrator"].TicketStatus = MagicMock()

    with patch.dict(sys.modules, mocks):
        yield mocks


@pytest.fixture
def daemon_module(_mock_daemon_imports):
    """Load factory.daemon directly to bypass factory.__init__."""
    spec = importlib.util.spec_from_file_location(
        "factory.daemon",
        PROJECT_ROOT / "factory" / "daemon.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["factory.daemon"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def daemon(daemon_module):
    """Create a FactoryDaemon with mocked managers."""
    d = daemon_module.FactoryDaemon(logger=MagicMock())
    d.orchestrator = MagicMock()
    d.pass_manager = MagicMock()
    d.heat_manager = MagicMock()
    d.escalation_engine = MagicMock()
    d.trust_manager = MagicMock()
    d.heartbeat_manager = MagicMock()
    return d


# ===========================
# Memory Review Tests
# ===========================


class TestMemoryReview:
    def test_review_processes_due_memories(self, daemon, daemon_module):
        mock_memory = MagicMock()
        mock_memory.get_due.return_value = [
            {"id": "mem-001", "content": "test pattern"},
            {"id": "mem-002", "content": "another pattern"},
        ]
        daemon_module._memory_instance = mock_memory

        count = daemon.review_memories()

        assert count == 2
        assert mock_memory.review.call_count == 2
        mock_memory.review.assert_any_call("mem-001", rating=3)
        mock_memory.review.assert_any_call("mem-002", rating=3)
        assert daemon.stats["memories_reviewed"] == 2

    def test_review_no_due_memories(self, daemon, daemon_module):
        mock_memory = MagicMock()
        mock_memory.get_due.return_value = []
        daemon_module._memory_instance = mock_memory

        count = daemon.review_memories()

        assert count == 0
        mock_memory.review.assert_not_called()

    def test_review_no_memory_available(self, daemon, daemon_module):
        daemon_module._memory_instance = None

        count = daemon.review_memories()
        assert count == 0

    def test_review_handles_individual_failure(self, daemon, daemon_module):
        mock_memory = MagicMock()
        mock_memory.get_due.return_value = [
            {"id": "mem-001"},
            {"id": "mem-002"},
            {"id": "mem-003"},
        ]
        # Second review fails
        mock_memory.review.side_effect = [None, Exception("DB error"), None]
        daemon_module._memory_instance = mock_memory

        count = daemon.review_memories()

        # 2 succeed, 1 fails
        assert count == 2
        assert daemon.stats["memories_reviewed"] == 2

    def test_review_respects_batch_limit(self, daemon, daemon_module):
        mock_memory = MagicMock()
        daemon_module._memory_instance = mock_memory

        daemon.review_memories()

        mock_memory.get_due.assert_called_once_with(limit=daemon_module.MEMORY_REVIEW_BATCH)


# ===========================
# Reflection Trigger Tests
# ===========================


class TestReflectionTrigger:
    def test_reflection_skipped_on_non_interval_tick(self, daemon, daemon_module):
        daemon.ticks = 10  # Not on REFLECTION_INTERVAL boundary

        count = daemon.check_reflection()
        assert count == 0

    def test_reflection_triggers_at_interval(self, daemon, daemon_module):
        daemon.ticks = daemon_module.REFLECTION_INTERVAL - 1  # Next tick will be on boundary

        mock_memory = MagicMock()
        mock_memory.get_due.return_value = [{"id": f"m{i}"} for i in range(5)]
        daemon_module._memory_instance = mock_memory

        mock_agent = MagicMock()
        mock_agent.reflect = AsyncMock()
        daemon_module._reflection_agent = mock_agent

        count = daemon.check_reflection()

        assert count == 1
        mock_agent.reflect.assert_called_once_with(depth=1)
        assert daemon.stats["reflections_triggered"] == 1

    def test_reflection_skipped_insufficient_memories(self, daemon, daemon_module):
        daemon.ticks = daemon_module.REFLECTION_INTERVAL - 1

        mock_memory = MagicMock()
        mock_memory.get_due.return_value = [{"id": "m1"}]  # Only 1, need 3
        daemon_module._memory_instance = mock_memory

        mock_agent = MagicMock()
        daemon_module._reflection_agent = mock_agent

        count = daemon.check_reflection()

        assert count == 0
        mock_agent.reflect.assert_not_called()

    def test_reflection_skipped_no_agent(self, daemon, daemon_module):
        daemon.ticks = daemon_module.REFLECTION_INTERVAL - 1
        daemon_module._reflection_agent = None

        count = daemon.check_reflection()
        assert count == 0

    def test_reflection_handles_error(self, daemon, daemon_module):
        daemon.ticks = daemon_module.REFLECTION_INTERVAL - 1

        mock_memory = MagicMock()
        mock_memory.get_due.return_value = [{"id": f"m{i}"} for i in range(5)]
        daemon_module._memory_instance = mock_memory

        mock_agent = MagicMock()
        mock_agent.reflect = AsyncMock(side_effect=Exception("Swarm failed"))
        daemon_module._reflection_agent = mock_agent

        count = daemon.check_reflection()

        assert count == 0
        assert daemon.stats["reflections_triggered"] == 0


# ===========================
# Tick Integration Tests
# ===========================


class TestTickIntegration:
    def test_tick_calls_memory_review(self, daemon):
        daemon.review_memories = MagicMock(return_value=3)
        daemon.check_reflection = MagicMock(return_value=0)

        # Mock all other tick operations
        daemon.process_directives = MagicMock(return_value=0)
        daemon.process_tickets = MagicMock(return_value=0)
        daemon.check_passes = MagicMock(return_value=0)
        daemon.check_heartbeats = MagicMock(return_value=0)
        daemon.run_escalations = MagicMock(return_value=0)
        daemon.update_heat = MagicMock()
        daemon.check_trust = MagicMock(return_value=0)
        daemon.update_dashboard = MagicMock()

        daemon.tick()

        daemon.review_memories.assert_called_once()
        daemon.check_reflection.assert_called_once()

    def test_tick_order_preserved(self, daemon):
        """Memory review (8) and reflection (9) run after trust (7), before dashboard (10)."""
        call_order = []

        daemon.process_directives = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("directives") or 0
        )
        daemon.process_tickets = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("tickets") or 0
        )
        daemon.check_passes = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("passes") or 0
        )
        daemon.check_heartbeats = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("heartbeats") or 0
        )
        daemon.run_escalations = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("escalations") or 0
        )
        daemon.update_heat = MagicMock(side_effect=lambda: call_order.append("heat"))
        daemon.check_trust = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("trust") or 0
        )
        daemon.review_memories = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("memories") or 0
        )
        daemon.check_reflection = MagicMock(
            return_value=0, side_effect=lambda: call_order.append("reflection") or 0
        )
        daemon.update_dashboard = MagicMock(side_effect=lambda: call_order.append("dashboard"))

        daemon.tick()

        assert call_order == [
            "directives",
            "tickets",
            "passes",
            "heartbeats",
            "escalations",
            "heat",
            "trust",
            "memories",
            "reflection",
            "dashboard",
        ]
