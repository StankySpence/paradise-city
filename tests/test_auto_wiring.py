#!/usr/bin/env python3
"""
Auto-Wiring Integration Tests

Verifies that all cross-building integration points exist and are callable.
These tests verify the wiring exists, not that external services are running.

Sprint 2.5: Create auto-wiring integration test
"""

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is in path
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# =============================================================================
# Factory -> Memory Integration Tests
# =============================================================================


class TestFactoryMemoryIntegration:
    """Test Factory's integration with Memory for outcome persistence."""

    def test_memory_integration_module_imports(self):
        """Verify factory.memory_integration module can be imported."""
        from factory import memory_integration

        assert hasattr(memory_integration, "persist_outcome")
        assert hasattr(memory_integration, "persist_escalation")
        assert hasattr(memory_integration, "get_memory")
        assert hasattr(memory_integration, "OutcomeData")
        assert hasattr(memory_integration, "format_outcome_content")
        assert hasattr(memory_integration, "build_metadata")

    def test_outcome_data_dataclass(self):
        """Verify OutcomeData dataclass is properly defined."""
        from factory.memory_integration import OutcomeData

        outcome = OutcomeData(
            ticket_id="TKT-001",
            description="Test task",
            station="builder",
            success=True,
            duration_seconds=120.0,
            turns=5,
            cost=0.05,
        )

        assert outcome.ticket_id == "TKT-001"
        assert outcome.success is True
        assert outcome.error is None

    def test_format_outcome_content(self):
        """Verify outcome formatting for memory storage."""
        from factory.memory_integration import OutcomeData, format_outcome_content

        outcome = OutcomeData(
            ticket_id="TKT-001",
            description="Test task",
            station="builder",
            success=True,
            duration_seconds=120.0,
            turns=5,
            cost=0.05,
        )

        content = format_outcome_content(outcome)

        assert "Test task" in content
        assert "succeeded" in content
        assert "builder" in content

    def test_build_metadata(self):
        """Verify metadata building for memory storage."""
        from factory.memory_integration import OutcomeData, build_metadata

        outcome = OutcomeData(
            ticket_id="TKT-001",
            description="Test task",
            station="builder",
            success=True,
            duration_seconds=120.0,
            turns=5,
            cost=0.05,
        )

        metadata = build_metadata(outcome)

        assert metadata["source"] == "factory"
        assert metadata["ticket_id"] == "TKT-001"
        assert metadata["station"] == "builder"
        assert metadata["success"] is True
        assert "timestamp" in metadata

    def test_persist_outcome_graceful_without_memory(self):
        """Verify persist_outcome returns None gracefully when Memory unavailable."""
        from factory.memory_integration import persist_outcome

        # Create a mock ticket
        @dataclass
        class MockTicket:
            id: str = "TKT-001"
            description: str = "Test task"
            station: Optional[str] = "builder"
            started_at: Optional[datetime] = None
            completed_at: Optional[datetime] = None
            turns: int = 5
            cost: float = 0.05

        ticket = MockTicket()

        # Mock get_memory to return None (memory unavailable)
        with patch("factory.memory_integration.get_memory", return_value=None):
            result = persist_outcome(ticket, success=True)

        # Should return None gracefully, not raise
        assert result is None

    def test_persist_outcome_with_mock_memory(self):
        """Verify persist_outcome calls Memory.add when available."""
        from factory.memory_integration import persist_outcome

        @dataclass
        class MockTicket:
            id: str = "TKT-001"
            description: str = "Test task"
            station: Optional[str] = "builder"
            started_at: datetime = datetime.now()
            completed_at: datetime = datetime.now()
            turns: int = 5
            cost: float = 0.05

        ticket = MockTicket()

        # Create mock memory that returns an ID
        mock_memory = MagicMock()
        mock_memory.add.return_value = "MEM-001"

        with patch("factory.memory_integration.get_memory", return_value=mock_memory):
            result = persist_outcome(ticket, success=True)

        assert result == "MEM-001"
        mock_memory.add.assert_called_once()


# =============================================================================
# RepairShop -> Memory Integration Tests
# =============================================================================


class TestRepairShopMemoryIntegration:
    """Test RepairShop's integration with Memory for fix pattern storage."""

    def test_repairshop_has_memory_enabled_property(self):
        """Verify RepairShop has memory_enabled property."""
        from repairshop import RepairShop

        # Create engine instance (uses default path)
        engine = RepairShop()

        # Verify property exists and is boolean
        assert hasattr(engine, "memory_enabled")
        assert isinstance(engine.memory_enabled, bool)

    def test_repairshop_has_recall_similar_fixes(self):
        """Verify RepairShop has recall_similar_fixes method."""
        from repairshop import RepairShop

        engine = RepairShop()

        assert hasattr(engine, "recall_similar_fixes")
        assert callable(engine.recall_similar_fixes)

    def test_recall_similar_fixes_returns_list_without_memory(self):
        """Verify recall_similar_fixes returns empty list when memory unavailable."""
        from repairshop import RepairShop

        engine = RepairShop()

        with patch("repairshop.core.get_memory", return_value=None):
            result = engine.recall_similar_fixes("TypeError", "NoneType has no attribute")

        assert result == []

    def test_store_fix_pattern_graceful_without_memory(self):
        """Verify _store_fix_pattern handles missing memory gracefully."""
        from repairshop import CaseStatus, DiagnosticCase, RepairShop

        engine = RepairShop()

        case = DiagnosticCase(
            id="CASE-001",
            ticket_id="TKT-001",
            error_type="TypeError",
            error_message="NoneType has no attribute 'foo'",
            stack_trace=None,
            status=CaseStatus.RESOLVED,
            diagnosis="Missing null check",
            fix_recommendation="Add None check before access",
        )

        with patch("repairshop.core.get_memory", return_value=None):
            result = engine._store_fix_pattern(case)

        assert result is None


# =============================================================================
# Control Tower -> Postal Integration Tests
# =============================================================================


class TestControlTowerPostalIntegration:
    """Test Control Tower's integration with Postal for notifications."""

    def test_directive_issuer_has_postal_enabled_property(self):
        """Verify DirectiveIssuer has postal_enabled property."""
        from controltower.directives import DirectiveIssuer

        issuer = DirectiveIssuer()

        assert hasattr(issuer, "postal_enabled")
        assert isinstance(issuer.postal_enabled, bool)

    def test_directive_issuer_has_notify_methods(self):
        """Verify DirectiveIssuer has notification methods."""
        from controltower.directives import DirectiveIssuer

        issuer = DirectiveIssuer()

        assert hasattr(issuer, "_notify_directive_created")
        assert hasattr(issuer, "_notify_directive_completed")
        assert callable(issuer._notify_directive_created)
        assert callable(issuer._notify_directive_completed)

    def test_notify_methods_graceful_without_postal(self):
        """Verify notification methods don't raise when Postal unavailable."""
        from controltower.directives import DirectiveIssuer

        issuer = DirectiveIssuer()

        # Mock _slack_channel to be None and SlackChannel import to fail
        issuer._slack_channel = None
        with patch(
            "controltower.directives.DirectiveIssuer.postal_enabled",
            new_callable=lambda: property(lambda self: False),
        ):
            # Should not raise - we set _slack_channel directly and check graceful handling
            pass

        # Alternative: directly test with no Slack channel
        issuer._slack_channel = None
        # The property will try to initialize SlackChannel, which may not be available
        # So we test that the notify methods handle postal_enabled=False gracefully
        original_postal_enabled = DirectiveIssuer.postal_enabled

        try:
            # Temporarily override postal_enabled property to return False
            DirectiveIssuer.postal_enabled = property(lambda self: False)

            # Should not raise
            issuer._notify_directive_created("DIR-001", "Test directive", "factory", "P2")
            issuer._notify_directive_completed("DIR-001", "Test directive")
        finally:
            # Restore original property
            DirectiveIssuer.postal_enabled = original_postal_enabled


# =============================================================================
# Academy -> Memory Integration Tests
# =============================================================================


class TestAcademyMemoryIntegration:
    """Test Academy's integration with Memory for routing feedback."""

    def test_academy_integration_module_imports(self):
        """Verify customs.integration module can be imported (or academy.integration fallback)."""
        try:
            from customs import integration
        except ImportError:
            from academy import integration  # backwards compat

        assert hasattr(integration, "store_routing_outcome")
        assert hasattr(integration, "query_routing_history")
        assert hasattr(integration, "get_routing_stats")
        assert hasattr(integration, "get_memory")
        assert hasattr(integration, "RoutingOutcome")

    def test_routing_outcome_dataclass(self):
        """Verify RoutingOutcome dataclass is properly defined."""
        try:
            from customs.integration import RoutingOutcome
        except ImportError:
            from academy.integration import RoutingOutcome  # backwards compat

        outcome = RoutingOutcome(
            task_type="debug",
            tier_used="balanced",
            model_used="ollama:nemotron-3-nano",
            success=True,
            feedback="Completed in 2 iterations",
        )

        assert outcome.task_type == "debug"
        assert outcome.success is True

    def test_routing_outcome_to_memory_content(self):
        """Verify RoutingOutcome formats content for memory."""
        try:
            from customs.integration import RoutingOutcome
        except ImportError:
            from academy.integration import RoutingOutcome  # backwards compat

        outcome = RoutingOutcome(
            task_type="debug",
            tier_used="balanced",
            model_used="ollama:nemotron-3-nano",
            success=True,
            feedback="Fixed in 2 iterations",
            iterations=2,
        )

        content = outcome.to_memory_content()

        assert "debug" in content
        assert "succeeded" in content
        assert "balanced" in content
        assert "Iterations: 2" in content

    def test_routing_outcome_to_metadata(self):
        """Verify RoutingOutcome builds metadata correctly."""
        try:
            from customs.integration import RoutingOutcome
        except ImportError:
            from academy.integration import RoutingOutcome  # backwards compat

        outcome = RoutingOutcome(
            task_type="debug",
            tier_used="balanced",
            model_used="ollama:nemotron-3-nano",
            success=True,
        )

        metadata = outcome.to_metadata()

        assert metadata["source"] == "customs_routing"
        assert metadata["type"] == "routing_outcome"
        assert metadata["task_type"] == "debug"
        assert metadata["tier"] == "balanced"
        assert metadata["success"] is True

    def test_store_routing_outcome_graceful_without_memory(self):
        """Verify store_routing_outcome returns None when Memory unavailable."""
        try:
            from customs.integration import store_routing_outcome
        except ImportError:
            from academy.integration import store_routing_outcome  # backwards compat

        with patch("customs.integration.get_memory", return_value=None):
            result = store_routing_outcome(
                task_type="debug",
                tier_used="balanced",
                model_used="ollama:nemotron-3-nano",
                success=True,
            )

        assert result is None

    def test_store_routing_outcome_with_mock_memory(self):
        """Verify store_routing_outcome calls Memory.add when available."""
        try:
            from customs.integration import store_routing_outcome
        except ImportError:
            from academy.integration import store_routing_outcome  # backwards compat

        mock_memory = MagicMock()
        mock_memory.add.return_value = "MEM-002"

        with patch("customs.integration.get_memory", return_value=mock_memory):
            result = store_routing_outcome(
                task_type="debug",
                tier_used="balanced",
                model_used="ollama:nemotron-3-nano",
                success=True,
            )

        assert result == "MEM-002"
        mock_memory.add.assert_called_once()

    def test_query_routing_history_returns_list_without_memory(self):
        """Verify query_routing_history returns empty list when Memory unavailable."""
        try:
            from customs.integration import query_routing_history
        except ImportError:
            from academy.integration import query_routing_history  # backwards compat

        with patch("customs.integration.get_memory", return_value=None):
            result = query_routing_history(task_type="debug")

        assert result == []

    def test_get_routing_stats_returns_empty_stats_without_history(self):
        """Verify get_routing_stats returns empty stats when no history."""
        try:
            from customs.integration import get_routing_stats
        except ImportError:
            from academy.integration import get_routing_stats  # backwards compat

        with patch("customs.integration.query_routing_history", return_value=[]):
            result = get_routing_stats()

        assert result["total_outcomes"] == 0
        assert result["overall_success_rate"] == 0.0
        assert result["best_tier"] is None


# =============================================================================
# Cross-Building Integration Summary Test
# =============================================================================


class TestAutoWiringSummary:
    """Summary test to verify all auto-wiring points are in place."""

    def test_all_memory_integrations_exist(self):
        """Verify all buildings have Memory integration points."""
        # Factory
        from factory.memory_integration import get_memory, persist_outcome

        assert callable(persist_outcome)
        assert callable(get_memory)

        # RepairShop
        from repairshop import RepairShop

        engine = RepairShop()
        assert hasattr(engine, "memory_enabled")
        assert hasattr(engine, "recall_similar_fixes")

        # Academy/Customs
        try:
            from customs.integration import query_routing_history, store_routing_outcome
        except ImportError:
            from academy.integration import query_routing_history, store_routing_outcome  # backwards compat

        assert callable(store_routing_outcome)
        assert callable(query_routing_history)

    def test_all_postal_integrations_exist(self):
        """Verify all buildings have Postal integration points."""
        # Control Tower
        from controltower.directives import DirectiveIssuer

        issuer = DirectiveIssuer()
        assert hasattr(issuer, "postal_enabled")
        assert hasattr(issuer, "_notify_directive_created")

    def test_all_integrations_graceful_degradation(self):
        """Verify all integrations handle missing services gracefully."""
        try:
            from customs.integration import query_routing_history, store_routing_outcome
        except ImportError:
            from academy.integration import query_routing_history, store_routing_outcome  # backwards compat
        from factory.memory_integration import persist_outcome
        from repairshop import RepairShop

        # All should return None/empty without raising
        with patch("factory.memory_integration.get_memory", return_value=None):

            @dataclass
            class MockTicket:
                id: str = "TKT-001"
                description: str = "Test"
                station: Optional[str] = None
                started_at: Optional[datetime] = None
                completed_at: Optional[datetime] = None
                turns: int = 0
                cost: float = 0.0

            assert persist_outcome(MockTicket()) is None

        with patch("customs.integration.get_memory", return_value=None):
            assert store_routing_outcome("test", "fast", "local", True) is None
            assert query_routing_history() == []

        with patch("repairshop.core.get_memory", return_value=None):
            engine = RepairShop()
            assert engine.recall_similar_fixes("Error", "msg") == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
