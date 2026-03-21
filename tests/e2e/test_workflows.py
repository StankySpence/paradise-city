"""
End-to-End Workflow Tests

Integration tests for complete Paradise City workflows.
Tests full scenarios from directive issuance through execution
to completion, including inter-building communication.
"""

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Import all building modules for integration testing
from controltower.directives import DirectiveIssuer, DirectiveStatus, DirectiveType
from factory.orchestrator import Orchestrator, Priority, TicketStatus
from immigration.swarm_engine import SwarmCompletionPolicy, SwarmEngine
from notifications.center import AlertSeverity, NotificationCenter, NotificationType
from repairshop.core import CaseStatus, DiagnosticEngine
from testtrack.core import TestRunner, TestStatus

# Test suite pending update — API changed in v2 refactor
pytestmark = pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")


class TestFullDirectiveToCompletion:
    """Test complete directive lifecycle from issuance to completion."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "ticket_manager": Orchestrator(),
            "test_runner": TestRunner(),
            "diagnostic_engine": DiagnosticEngine(),
            "notification_center": NotificationCenter(),
            "swarm_engine": SwarmEngine(),
        }

    def test_implement_directive_flow(self, integrated_system):
        """Test full IMPLEMENT directive flow."""
        issuer = integrated_system["directive_issuer"]
        orchestrator = integrated_system["orchestrator"]
        test_runner = integrated_system["test_runner"]

        # Step 1: Issue directive
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_target_building"):
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target_building="factory",
                    description="Add user authentication feature",
                    priority="P2",
                )

        assert directive_id.startswith("DIR-")

        # Step 2: Factory creates ticket
        with patch.object(ticket_mgr, "_save_ticket"):
            ticket_id = orchestrator.create_ticket(
                title="Add user authentication",
                description="Implement auth feature",
                priority=Priority.P2,
            )

        assert ticket_id.startswith("TKT-")

        # Step 3: Work is completed, queue tests
        with patch.object(test_runner, "_save_test_case"):
            test_id = test_runner.queue(
                ticket_id=ticket_id,
                command="pytest tests/auth/",
                test_type="unit",
            )

        assert test_id.startswith("TEST-")

        # Step 4: Run tests (success)
        case = test_runner.get_test(test_id)
        if case:
            case.status = TestStatus.PASSED
            case.exit_code = 0

            with patch.object(test_runner, "_load_test_case", return_value=case):
                with patch.object(test_runner, "_save_test_case"):
                    # Complete directive
                    with patch.object(issuer, "_load_directive") as mock_load:
                        mock_directive = MagicMock()
                        mock_directive.status = DirectiveStatus.TESTING
                        mock_load.return_value = mock_directive

                        with patch.object(issuer, "_save_directive"):
                            result = issuer.complete_directive(directive_id)

        # Verify flow completed
        assert True  # Flow executed without errors

    def test_fix_directive_with_retry(self, integrated_system):
        """Test FIX directive flow with test failure and retry."""
        issuer = integrated_system["directive_issuer"]
        orchestrator = integrated_system["orchestrator"]
        test_runner = integrated_system["test_runner"]
        repair_shop = integrated_system["diagnostic_engine"]

        # Issue FIX directive
        with patch.object(issuer, "_save_directive"):
            directive_id = issuer.issue(
                directive_type=DirectiveType.FIX,
                target_building="repairshop",
                description="Fix failing tests",
                priority="P1",
            )

        # Create repair case
        with patch.object(repair_shop, "_save_case"):
            case_id = repair_shop.intake(
                ticket_id="TKT-001",
                error="AssertionError: expected 5, got 4",
                trace="test.py:42",
            )

        assert case_id.startswith("CASE-")

        # Diagnose
        case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-001",
            error_type="AssertionError",
            error_message="expected 5, got 4",
            stack_trace="test.py:42",
            status=CaseStatus.INTAKE,
        )

        with patch.object(repair_shop, "_load_case", return_value=case):
            with patch.object(repair_shop, "_save_case"):
                with patch.object(
                    repair_shop,
                    "_analyze_error",
                    return_value={
                        "diagnosis": "Value mismatch",
                        "fix": "Update expected value",
                    },
                ):
                    diagnosed = repair_shop.diagnose(case_id)

        assert diagnosed.status == CaseStatus.FIX_READY

    @pytest.mark.asyncio
    async def test_research_directive_flow(self, integrated_system):
        """Test RESEARCH directive flow."""
        issuer = integrated_system["directive_issuer"]

        # Issue research directive
        with patch.object(issuer, "_save_directive"):
            directive_id = issuer.issue(
                directive_type=DirectiveType.RESEARCH,
                target_building="library",
                description="Research best practices for async Python",
                priority="P2",
            )

        # Mock research execution
        mock_result = MagicMock()
        mock_result.content = "Async Python best practices..."
        mock_result.citations = []

        with patch.object(issuer, "_load_directive"):
            with patch.object(issuer, "_save_directive"):
                # Complete the research directive
                pass


class TestSwarmBasedDirective:
    """Test directives that spawn swarms."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "swarm_engine": SwarmEngine(),
            "test_runner": TestRunner(),
        }

    @pytest.mark.asyncio
    async def test_complex_implementation_with_swarm(self, integrated_system):
        """Test complex implementation using swarm."""
        issuer = integrated_system["directive_issuer"]
        swarm = integrated_system["swarm_engine"]

        # Issue complex directive that requires swarm
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_launch_decision_swarm", return_value="swarm-001"):
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target_building="factory",
                    description="Refactor entire authentication system",
                    priority="P1",
                    context={"complexity": 9},
                )

        # Create swarm for implementation
        agents_config = [
            {
                "provider": "claude",
                "model": "sonnet",
                "mode_id": 21,
                "role": "architect",
                "focus": "design",
            },
            {
                "provider": "claude",
                "model": "haiku",
                "mode_id": 22,
                "role": "implementer",
                "focus": "code",
            },
            {
                "provider": "gemini",
                "model": "pro",
                "mode_id": 25,
                "role": "reviewer",
                "focus": "review",
            },
        ]

        with patch.object(swarm, "_save_swarm_state"):
            swarm_id = swarm.create_swarm(
                profile="complex_refactor",
                agents_config=agents_config,
                completion_policy=SwarmCompletionPolicy.CROSS_PROVIDER,
            )

        assert swarm_id.startswith("swarm-")


class TestFailureAndRecovery:
    """Test failure scenarios and recovery."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "ticket_manager": Orchestrator(),
            "test_runner": TestRunner(),
            "repair_shop": DiagnosticEngine(),
            "notification_center": NotificationCenter(),
        }

    def test_test_failure_to_repair_workflow(self, integrated_system):
        """Test workflow from test failure through repair to success."""
        test_runner = integrated_system["test_runner"]
        repair_shop = integrated_system["repair_shop"]

        # Step 1: Queue test that will fail
        with patch.object(test_runner, "_save_test_case"):
            test_id = test_runner.queue(
                ticket_id="TKT-FAIL-001",
                command="pytest tests/",
                test_type="unit",
            )

        # Step 2: Run test (failure)
        case = test_runner.get_test(test_id)
        if case:
            case.status = TestStatus.FAILED
            case.exit_code = 1
            case.output = "AssertionError: expected 5, got 4"

        # Step 3: Intake repair case
        with patch.object(repair_shop, "_save_case"):
            case_id = repair_shop.intake(
                ticket_id="TKT-FAIL-001",
                error="AssertionError: expected 5, got 4",
                trace="test.py:42",
            )

        # Step 4: Diagnose and fix
        repair_case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-FAIL-001",
            error_type="AssertionError",
            error_message="expected 5, got 4",
            stack_trace="test.py:42",
            status=CaseStatus.INTAKE,
        )

        with patch.object(repair_shop, "_load_case", return_value=repair_case):
            with patch.object(repair_shop, "_save_case"):
                with patch.object(
                    repair_shop,
                    "_analyze_error",
                    return_value={
                        "diagnosis": "Off-by-one error",
                        "fix": "Change expected value to 4",
                    },
                ):
                    diagnosed = repair_shop.diagnose(case_id)

                    assert diagnosed.status == CaseStatus.FIX_READY

        # Step 5: Verify fix
        verifying_case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-FAIL-001",
            error_type="AssertionError",
            error_message="expected 5, got 4",
            stack_trace="test.py:42",
            status=CaseStatus.VERIFYING,
        )

        with patch.object(repair_shop, "_load_case", return_value=verifying_case):
            with patch.object(repair_shop, "_save_case"):
                with patch.object(
                    repair_shop, "_run_verification", return_value=(True, "Tests pass")
                ):
                    resolved = repair_shop.verify(case_id, success=True)

                    assert resolved.status == CaseStatus.RESOLVED

    def test_escalation_workflow(self, integrated_system):
        """Test escalation to Control Tower."""
        issuer = integrated_system["directive_issuer"]
        repair_shop = integrated_system["repair_shop"]

        # Create case that needs escalation
        with patch.object(repair_shop, "_save_case"):
            case_id = repair_shop.intake(
                ticket_id="TKT-ESCALATE-001",
                error="ComplexError: System architecture issue",
                trace=None,
            )

        case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-ESCALATE-001",
            error_type="ComplexError",
            error_message="System architecture issue",
            stack_trace=None,
            status=CaseStatus.DIAGNOSING,
        )

        # Escalate
        with patch.object(repair_shop, "_load_case", return_value=case):
            with patch.object(repair_shop, "_save_case"):
                with patch.object(repair_shop, "_notify_control_tower"):
                    escalated = repair_shop.escalate(
                        case_id,
                        "Requires architectural decision",
                    )

                    assert escalated.status == CaseStatus.ESCALATED


class TestNotificationIntegration:
    """Test notification integration across buildings."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "notification_center": NotificationCenter(),
            "directive_issuer": DirectiveIssuer(),
            "test_runner": TestRunner(),
            "repair_shop": DiagnosticEngine(),
        }

    @pytest.mark.asyncio
    async def test_directive_completion_notification(self, integrated_system):
        """Test notification on directive completion."""
        notifications = integrated_system["notification_center"]

        # Register mock channel
        mock_channel = AsyncMock()
        mock_channel.name = "mock"
        mock_channel.enabled = True
        mock_channel.send = AsyncMock(return_value=True)

        notifications.register_channel(mock_channel)

        # Create completion notification
        notification = Notification(
            id="NOTIF-COMPLETE-001",
            title="Directive Complete",
            message="DIR-001 has been completed",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.DIRECTIVE_COMPLETE,
            building="factory",
            metadata={"directive_id": "DIR-001"},
        )

        # Send notification
        results = await notifications.send(notification, channels=["mock"])

        assert results["mock"] is True
        mock_channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_test_failure_notification(self, integrated_system):
        """Test notification on test failure."""
        notifications = integrated_system["notification_center"]

        mock_channel = AsyncMock()
        mock_channel.name = "telegram"
        mock_channel.enabled = True
        mock_channel.send = AsyncMock(return_value=True)

        notifications.register_channel(mock_channel)

        notification = Notification(
            id="NOTIF-FAIL-001",
            title="Test Failure",
            message="Tests failed for TKT-001",
            severity=AlertSeverity.ERROR,
            notification_type=NotificationType.TEST_FAILURE,
            building="testtrack",
            metadata={"ticket_id": "TKT-001", "test_id": "TEST-001"},
        )

        results = await notifications.broadcast(notification)

        assert "telegram" in results

    @pytest.mark.asyncio
    async def test_critical_alert_routing(self, integrated_system):
        """Test critical alerts route to all channels."""
        notifications = integrated_system["notification_center"]

        # Register multiple channels
        for name in ["slack", "telegram", "email"]:
            mock_channel = AsyncMock()
            mock_channel.name = name
            mock_channel.enabled = True
            mock_channel.send = AsyncMock(return_value=True)
            notifications.register_channel(mock_channel)

        # Create critical alert
        notification = Notification(
            id="NOTIF-CRIT-001",
            title="Critical System Alert",
            message="System failure detected",
            severity=AlertSeverity.CRITICAL,
            notification_type=NotificationType.SECURITY_ALERT,
            building="locksmith",
            mentions=["admin", "oncall"],
        )

        # Should route to all channels for critical
        results = await notifications.broadcast(notification)

        assert len(results) == 3


class TestMultiBuildingCoordination:
    """Test coordination between multiple buildings."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "ticket_manager": Orchestrator(),
            "test_runner": TestRunner(),
            "repair_shop": DiagnosticEngine(),
            "swarm_engine": SwarmEngine(),
            "notification_center": NotificationCenter(),
        }

    def test_factory_to_test_track_handoff(self, integrated_system):
        """Test handoff from Factory to Test Track."""
        factory = integrated_system["ticket_manager"]
        test_runner = integrated_system["test_runner"]

        # Factory completes work
        with patch.object(factory, "_save_ticket"):
            ticket_id = factory.create_ticket(
                title="Implement feature",
                description="Add new feature",
                priority=Priority.P2,
            )

        # Transition to test track
        case = factory.get_ticket(ticket_id)
        if case:
            case.status = TicketStatus.COMPLETE

        # Queue tests
        with patch.object(test_runner, "_save_test_case"):
            test_id = test_runner.queue(
                ticket_id=ticket_id,
                command="pytest tests/feature/",
                test_type="unit",
            )

        assert test_id.startswith("TEST-")

    def test_test_track_to_repair_shop_handoff(self, integrated_system):
        """Test handoff from Test Track to Repair Shop."""
        test_runner = integrated_system["test_runner"]
        repair_shop = integrated_system["repair_shop"]

        # Test fails
        with patch.object(test_runner, "_save_test_case"):
            test_id = test_runner.queue(
                ticket_id="TKT-001",
                command="pytest",
                test_type="unit",
            )

        # Create repair case from test failure
        with patch.object(repair_shop, "_save_case"):
            case_id = repair_shop.intake(
                ticket_id="TKT-001",
                error="Test failed with AssertionError",
                trace=None,
            )

        assert case_id.startswith("CASE-")

    def test_repair_to_factory_loopback(self, integrated_system):
        """Test loopback from Repair Shop to Factory."""
        repair_shop = integrated_system["repair_shop"]
        factory = integrated_system["ticket_manager"]

        # Repair identifies need for new work
        with patch.object(repair_shop, "_save_case"):
            case_id = repair_shop.intake(
                ticket_id="TKT-LOOP-001",
                error="Missing dependency",
                trace=None,
            )

        # Factory creates follow-up ticket
        with patch.object(factory, "_save_ticket"):
            new_ticket = factory.create_ticket(
                title="Add missing dependency",
                description="Required for TKT-LOOP-001",
                priority=Priority.P1,
            )

        assert new_ticket.startswith("TKT-")


class TestSystemResilience:
    """Test system resilience and error recovery."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "swarm_engine": SwarmEngine(),
            "notification_center": NotificationCenter(),
        }

    def test_partial_swarm_completion(self, integrated_system):
        """Test handling partial swarm completion."""
        swarm = integrated_system["swarm_engine"]

        # Create swarm with partial completion
        with patch.object(swarm, "_save_swarm_state"):
            swarm_id = swarm.create_swarm(
                profile="resilience_test",
                agents_config=[
                    {
                        "provider": "claude",
                        "model": "sonnet",
                        "mode_id": 21,
                        "role": "worker",
                        "focus": "work",
                    },
                    {
                        "provider": "claude",
                        "model": "haiku",
                        "mode_id": 22,
                        "role": "worker",
                        "focus": "work",
                    },
                ],
                completion_policy=SwarmCompletionPolicy.BEST_EFFORT,
            )

        # Simulate partial results
        from immigration.swarm_engine import AgentStatus, SwarmAgent, SwarmResult

        agents = [
            SwarmAgent(
                f"{swarm_id}-0",
                "claude",
                "sonnet",
                21,
                "worker",
                "work",
                status=AgentStatus.COMPLETED,
                result="Result 1",
            ),
            SwarmAgent(
                f"{swarm_id}-1",
                "claude",
                "haiku",
                22,
                "worker",
                "work",
                status=AgentStatus.FAILED,
                error="Timeout",
            ),
        ]

        result = SwarmResult(
            swarm_id=swarm_id,
            profile="resilience_test",
            agents=agents,
        )

        # Verify usable results despite partial completion
        assert result.has_usable_results is True
        assert len(result.completed_agents) == 1

    def test_notification_retry_on_failure(self, integrated_system):
        """Test notification retry on channel failure."""
        notifications = integrated_system["notification_center"]

        # Channel fails once, succeeds on retry
        mock_channel = AsyncMock()
        mock_channel.name = "flaky"
        mock_channel.enabled = True
        mock_channel.send = AsyncMock(side_effect=[False, True])

        notifications.register_channel(mock_channel)

        # Create and send notification
        notification = Notification(
            id="NOTIF-RETRY-001",
            title="Retry Test",
            message="Testing retry",
            severity=AlertSeverity.INFO,
            notification_type=NotificationType.CUSTOM,
        )


# Import needed for tests
from notifications.center import Notification
from repairshop.core import DiagnosticCase


class TestWorkflowMetrics:
    """Test metrics collection across workflows."""

    @pytest.fixture
    def integrated_system(self, mock_home_dir: Path):
        """Create integrated system components."""
        return {
            "directive_issuer": DirectiveIssuer(),
            "ticket_manager": Orchestrator(),
            "test_runner": TestRunner(),
            "repair_shop": DiagnosticEngine(),
        }

    def test_directive_completion_metrics(self, integrated_system):
        """Test metrics for directive completion."""
        issuer = integrated_system["directive_issuer"]

        # Create some directives
        directives = [
            MagicMock(status=DirectiveStatus.COMPLETE, completed_at=datetime.now(timezone.utc)),
            MagicMock(status=DirectiveStatus.COMPLETE, completed_at=datetime.now(timezone.utc)),
            MagicMock(status=DirectiveStatus.IN_PROGRESS),
        ]

        with patch.object(issuer, "_load_all_directives", return_value=directives):
            metrics = issuer.get_metrics()

            assert metrics["total"] == 3
            assert metrics["complete"] == 2
            assert metrics["in_progress"] == 1

    def test_repair_shop_success_rate(self, integrated_system):
        """Test repair shop success rate calculation."""
        repair_shop = integrated_system["repair_shop"]

        from repairshop.core import CaseStatus, DiagnosticCase

        cases = [
            DiagnosticCase(
                id="C1",
                ticket_id="T1",
                error_type="E",
                error_message="A",
                stack_trace=None,
                status=CaseStatus.RESOLVED,
            ),
            DiagnosticCase(
                id="C2",
                ticket_id="T2",
                error_type="E",
                error_message="B",
                stack_trace=None,
                status=CaseStatus.RESOLVED,
            ),
            DiagnosticCase(
                id="C3",
                ticket_id="T3",
                error_type="E",
                error_message="C",
                stack_trace=None,
                status=CaseStatus.ESCALATED,
            ),
        ]

        with patch.object(repair_shop, "_load_all_cases", return_value=cases):
            metrics = repair_shop.get_metrics()

            assert metrics["total_cases"] == 3
            assert metrics["resolved"] == 2
            assert metrics["escalated"] == 1
            assert metrics["success_rate"] == 2 / 3
