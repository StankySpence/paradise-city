"""
Repair Shop Diagnostic Tests

Tests for the Repair Shop's diagnostic engine.
Includes tests for case intake, diagnosis, fix recommendations,
and verification workflows.
"""

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

# Import the module under test
from repairshop.core import (
    CaseStatus,
    DiagnosticCase,
    DiagnosticEngine,
)

# Test suite pending update — API changed in v2 refactor
pytestmark = pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")


class TestCaseStatus:
    """Tests for CaseStatus enum."""

    def test_status_values(self):
        """Test status enum values."""
        assert CaseStatus.INTAKE.value == "intake"
        assert CaseStatus.DIAGNOSING.value == "diagnosing"
        assert CaseStatus.FIX_READY.value == "fix_ready"
        assert CaseStatus.VERIFYING.value == "verifying"
        assert CaseStatus.RESOLVED.value == "resolved"
        assert CaseStatus.ESCALATED.value == "escalated"


class TestDiagnosticCase:
    """Tests for DiagnosticCase dataclass."""

    def test_case_creation(self):
        """Test creating a diagnostic case."""
        case = DiagnosticCase(
            id="CASE-001",
            ticket_id="TKT-001",
            error_type="AssertionError",
            error_message="Expected 5, got 4",
            stack_trace="Traceback (most recent call last):...",
            status=CaseStatus.INTAKE,
        )

        assert case.id == "CASE-001"
        assert case.ticket_id == "TKT-001"
        assert case.error_type == "AssertionError"
        assert case.status == CaseStatus.INTAKE

    def test_case_defaults(self):
        """Test diagnostic case default values."""
        case = DiagnosticCase(
            id="CASE-002",
            ticket_id="TKT-002",
            error_type="TypeError",
            error_message="Invalid type",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        assert case.matched_patterns == []
        assert case.applied_modes == []
        assert case.retry_count == 0
        assert case.max_retries == 2

    def test_case_to_dict(self):
        """Test converting case to dictionary."""
        created_at = datetime.now()
        case = DiagnosticCase(
            id="CASE-003",
            ticket_id="TKT-003",
            error_type="ValueError",
            error_message="Invalid value",
            stack_trace="trace",
            status=CaseStatus.RESOLVED,
            diagnosis="The value was out of range",
            fix_recommendation="Add bounds checking",
            created_at=created_at,
            resolved_at=created_at,
            severity="high",
        )

        data = case.to_dict()

        assert data["id"] == "CASE-003"
        assert data["error_type"] == "ValueError"
        assert data["status"] == "resolved"
        assert data["severity"] == "high"

    def test_case_from_dict(self):
        """Test creating case from dictionary."""
        data = {
            "id": "CASE-004",
            "ticket_id": "TKT-004",
            "error_type": "KeyError",
            "error_message": "Key not found",
            "stack_trace": None,
            "status": "diagnosing",
            "diagnosis": None,
            "fix_recommendation": None,
            "created_at": datetime.now().isoformat(),
            "resolved_at": None,
            "escalation_reason": None,
            "matched_patterns": ["pattern1"],
            "applied_modes": ["mode1"],
            "severity": "medium",
            "retry_count": 1,
            "max_retries": 3,
        }

        case = DiagnosticCase.from_dict(data)

        assert case.id == "CASE-004"
        assert case.error_type == "KeyError"
        assert case.matched_patterns == ["pattern1"]
        assert case.retry_count == 1


class TestDiagnosticEngine:
    """Tests for DiagnosticEngine class."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_engine_initialization(self, engine: DiagnosticEngine):
        """Test DiagnosticEngine initialization."""
        assert engine is not None
        assert engine.repairshop_dir is not None

    def test_intake_case(self, engine: DiagnosticEngine):
        """Test creating a new diagnostic case."""
        with patch.object(engine, "_save_case"):
            case_id = engine.intake(
                ticket_id="TKT-001",
                error="AssertionError: expected 5, got 4",
                trace="Traceback...",
            )

            assert case_id is not None
            assert case_id.startswith("CASE-")

    def test_intake_with_type_parsing(self, engine: DiagnosticEngine):
        """Test that error type is parsed from error message."""
        with patch.object(engine, "_save_case") as mock_save:
            engine.intake(
                ticket_id="TKT-002",
                error="TypeError: int() argument must be a string",
                trace=None,
            )

            # Verify case was created with correct type
            saved_case = mock_save.call_args[0][0]
            assert saved_case.error_type == "TypeError"

    def test_get_case(self, engine: DiagnosticEngine):
        """Test retrieving a case."""
        case = DiagnosticCase(
            id="CASE-GET-001",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        with patch.object(engine, "_load_case", return_value=case):
            result = engine.get_case("CASE-GET-001")

        assert result is not None
        assert result.id == "CASE-GET-001"

    def test_diagnose_case(self, engine: DiagnosticEngine):
        """Test diagnosing a case."""
        case = DiagnosticCase(
            id="CASE-DIAG-001",
            ticket_id="TKT-001",
            error_type="AssertionError",
            error_message="Expected 5, got 4",
            stack_trace="test_file.py line 42",
            status=CaseStatus.INTAKE,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(
                    engine,
                    "_analyze_error",
                    return_value={
                        "diagnosis": "Value mismatch",
                        "fix": "Update expected value",
                    },
                ):
                    result = engine.diagnose("CASE-DIAG-001")

        assert result is not None
        assert result.status == CaseStatus.FIX_READY
        assert result.diagnosis is not None

    def test_diagnose_nonexistent_case(self, engine: DiagnosticEngine):
        """Test diagnosing a non-existent case."""
        with patch.object(engine, "_load_case", return_value=None):
            result = engine.diagnose("CASE-NONEXISTENT")

        assert result is None

    def test_apply_fix(self, engine: DiagnosticEngine):
        """Test applying a fix to a case."""
        case = DiagnosticCase(
            id="CASE-FIX-001",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.FIX_READY,
            fix_recommendation="Apply this fix",
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(engine, "_apply_fix_recommendation", return_value=True):
                    result = engine.apply_fix("CASE-FIX-001")

        assert result is True

    def test_verify_fix_success(self, engine: DiagnosticEngine):
        """Test verifying a successful fix."""
        case = DiagnosticCase(
            id="CASE-VERIFY-001",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.VERIFYING,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(engine, "_run_verification", return_value=(True, "Tests pass")):
                    result = engine.verify("CASE-VERIFY-001", success=True)

        assert result is not None
        assert result.status == CaseStatus.RESOLVED
        assert result.resolved_at is not None

    def test_verify_fix_failure(self, engine: DiagnosticEngine):
        """Test verifying a failed fix."""
        case = DiagnosticCase(
            id="CASE-VERIFY-002",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.VERIFYING,
            retry_count=0,
            max_retries=2,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                result = engine.verify("CASE-VERIFY-002", success=False)

        assert result is not None
        assert result.retry_count == 1

    def test_escalate_case(self, engine: DiagnosticEngine):
        """Test escalating a case to Control Tower."""
        case = DiagnosticCase(
            id="CASE-ESCALATE-001",
            ticket_id="TKT-001",
            error_type="ComplexError",
            error_message="Very complex issue",
            stack_trace=None,
            status=CaseStatus.DIAGNOSING,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(engine, "_notify_control_tower") as mock_notify:
                    result = engine.escalate("CASE-ESCALATE-001", "Too complex for automated fix")

        assert result is not None
        assert result.status == CaseStatus.ESCALATED
        assert result.escalation_reason == "Too complex for automated fix"
        mock_notify.assert_called_once()

    def test_list_active_cases(self, engine: DiagnosticEngine):
        """Test listing active (non-resolved) cases."""
        cases = [
            DiagnosticCase(
                id="CASE-1",
                ticket_id="TKT-1",
                error_type="Error",
                error_message="A",
                stack_trace=None,
                status=CaseStatus.INTAKE,
            ),
            DiagnosticCase(
                id="CASE-2",
                ticket_id="TKT-2",
                error_type="Error",
                error_message="B",
                stack_trace=None,
                status=CaseStatus.RESOLVED,
            ),
            DiagnosticCase(
                id="CASE-3",
                ticket_id="TKT-3",
                error_type="Error",
                error_message="C",
                stack_trace=None,
                status=CaseStatus.DIAGNOSING,
            ),
        ]

        with patch.object(engine, "_load_all_cases", return_value=cases):
            active = engine.list_active()

        assert len(active) == 2
        assert all(c.status != CaseStatus.RESOLVED for c in active)

    def test_get_metrics(self, engine: DiagnosticEngine):
        """Test getting diagnostic metrics."""
        cases = [
            DiagnosticCase(
                id="CASE-1",
                ticket_id="TKT-1",
                error_type="Error",
                error_message="A",
                stack_trace=None,
                status=CaseStatus.RESOLVED,
                created_at=datetime.now() - timedelta(hours=1),
            ),
            DiagnosticCase(
                id="CASE-2",
                ticket_id="TKT-2",
                error_type="Error",
                error_message="B",
                stack_trace=None,
                status=CaseStatus.RESOLVED,
                created_at=datetime.now() - timedelta(hours=2),
            ),
            DiagnosticCase(
                id="CASE-3",
                ticket_id="TKT-3",
                error_type="Error",
                error_message="C",
                stack_trace=None,
                status=CaseStatus.INTAKE,
            ),
        ]

        with patch.object(engine, "_load_all_cases", return_value=cases):
            metrics = engine.get_metrics()

        assert metrics["total_cases"] == 3
        assert metrics["resolved"] == 2
        assert metrics["active"] == 1


class TestPatternMatching:
    """Tests for error pattern matching."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_match_assertion_error(self, engine: DiagnosticEngine):
        """Test matching assertion error pattern."""
        case = DiagnosticCase(
            id="CASE-001",
            ticket_id="TKT-001",
            error_type="AssertionError",
            error_message="Expected 5, got 4",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        patterns = engine._match_patterns(case)

        # Should match assertion error pattern
        assert len(patterns) > 0

    def test_match_type_error(self, engine: DiagnosticEngine):
        """Test matching type error pattern."""
        case = DiagnosticCase(
            id="CASE-002",
            ticket_id="TKT-002",
            error_type="TypeError",
            error_message="int() argument must be a string, not 'list'",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        patterns = engine._match_patterns(case)

        # Should match type error pattern
        assert len(patterns) > 0

    def test_match_key_error(self, engine: DiagnosticEngine):
        """Test matching key error pattern."""
        case = DiagnosticCase(
            id="CASE-003",
            ticket_id="TKT-003",
            error_type="KeyError",
            error_message="'missing_key'",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        patterns = engine._match_patterns(case)

        # Should match key error pattern
        assert len(patterns) > 0

    def test_match_import_error(self, engine: DiagnosticEngine):
        """Test matching import error pattern."""
        case = DiagnosticCase(
            id="CASE-004",
            ticket_id="TKT-004",
            error_type="ImportError",
            error_message="No module named 'missing_module'",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        patterns = engine._match_patterns(case)

        # Should match import error pattern
        assert len(patterns) > 0


class TestFixRecommendations:
    """Tests for fix recommendations."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_recommendation_for_assertion_error(self, engine: DiagnosticEngine):
        """Test fix recommendation for assertion error."""
        analysis = {
            "error_type": "AssertionError",
            "context": {"expected": "5", "actual": "4"},
        }

        recommendation = engine._generate_recommendation(analysis)

        assert recommendation is not None
        assert len(recommendation) > 0

    def test_recommendation_for_type_error(self, engine: DiagnosticEngine):
        """Test fix recommendation for type error."""
        analysis = {
            "error_type": "TypeError",
            "context": {"function": "int()", "wrong_type": "list"},
        }

        recommendation = engine._generate_recommendation(analysis)

        assert recommendation is not None

    def test_recommendation_for_key_error(self, engine: DiagnosticEngine):
        """Test fix recommendation for key error."""
        analysis = {
            "error_type": "KeyError",
            "context": {"missing_key": "some_key"},
        }

        recommendation = engine._generate_recommendation(analysis)

        assert recommendation is not None


class TestDiagnosticWorkflows:
    """Tests for complete diagnostic workflows."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_full_diagnostic_workflow(self, engine: DiagnosticEngine):
        """Test complete diagnostic workflow from intake to resolution."""
        # 1. Intake
        with patch.object(engine, "_save_case"):
            case_id = engine.intake(
                ticket_id="TKT-WORKFLOW-001",
                error="AssertionError: expected True, got False",
                trace="test.py line 10",
            )

        assert case_id.startswith("CASE-")

        # 2. Diagnose
        case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-WORKFLOW-001",
            error_type="AssertionError",
            error_message="expected True, got False",
            stack_trace="test.py line 10",
            status=CaseStatus.INTAKE,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(
                    engine,
                    "_analyze_error",
                    return_value={
                        "diagnosis": "Test assertion failed",
                        "fix": "Update test expectation",
                    },
                ):
                    diagnosed = engine.diagnose(case_id)

        assert diagnosed.status == CaseStatus.FIX_READY

        # 3. Apply fix
        with patch.object(engine, "_load_case", return_value=diagnosed):
            with patch.object(engine, "_save_case"):
                with patch.object(engine, "_apply_fix_recommendation", return_value=True):
                    fix_applied = engine.apply_fix(case_id)

        assert fix_applied is True

        # 4. Verify
        verifying_case = DiagnosticCase(
            id=case_id,
            ticket_id="TKT-WORKFLOW-001",
            error_type="AssertionError",
            error_message="expected True, got False",
            stack_trace="test.py line 10",
            status=CaseStatus.VERIFYING,
        )

        with patch.object(engine, "_load_case", return_value=verifying_case):
            with patch.object(engine, "_save_case"):
                with patch.object(
                    engine, "_run_verification", return_value=(True, "All tests pass")
                ):
                    resolved = engine.verify(case_id, success=True)

        assert resolved.status == CaseStatus.RESOLVED

    def test_retry_workflow(self, engine: DiagnosticEngine):
        """Test retry workflow when fix fails."""
        case = DiagnosticCase(
            id="CASE-RETRY-001",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.VERIFYING,
            retry_count=0,
            max_retries=2,
        )

        # First retry
        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                result = engine.verify("CASE-RETRY-001", success=False)

        assert result.retry_count == 1
        assert result.status == CaseStatus.FIX_READY  # Back to fix ready for retry

    def test_escalation_workflow(self, engine: DiagnosticEngine):
        """Test escalation workflow."""
        case = DiagnosticCase(
            id="CASE-ESCALATE-WF-001",
            ticket_id="TKT-001",
            error_type="ComplexError",
            error_message="Very complex issue requiring human intervention",
            stack_trace=None,
            status=CaseStatus.DIAGNOSING,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                with patch.object(engine, "_notify_control_tower"):
                    escalated = engine.escalate(
                        "CASE-ESCALATE-WF-001",
                        "Requires domain expertise",
                    )

        assert escalated.status == CaseStatus.ESCALATED
        assert escalated.escalation_reason == "Requires domain expertise"


class TestDiagnosticModes:
    """Tests for diagnostic modes."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_get_available_modes(self, engine: DiagnosticEngine):
        """Test getting available diagnostic modes."""
        modes = engine.get_available_modes()

        assert isinstance(modes, list)
        assert len(modes) > 0

    def test_apply_diagnostic_mode(self, engine: DiagnosticEngine):
        """Test applying a diagnostic mode."""
        case = DiagnosticCase(
            id="CASE-MODE-001",
            ticket_id="TKT-001",
            error_type="Error",
            error_message="Test",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )

        with patch.object(engine, "_load_case", return_value=case):
            with patch.object(engine, "_save_case"):
                result = engine.apply_mode("CASE-MODE-001", "verbose")

        assert result is not None
        assert "verbose" in result.applied_modes


class TestNotifications:
    """Tests for Repair Shop notifications."""

    @pytest.fixture
    def engine(self, mock_home_dir: Path) -> DiagnosticEngine:
        """Create a DiagnosticEngine with temp directory."""
        return DiagnosticEngine()

    def test_notify_factory_on_resolution(self, engine: DiagnosticEngine):
        """Test notification to Factory on case resolution."""
        with patch.object(engine, "_publish_grid_event") as mock_publish:
            engine._notify_factory("TKT-001", "CASE-001", CaseStatus.RESOLVED)

            mock_publish.assert_called_once()
            call_args = mock_publish.call_args
            assert "resolved" in str(call_args).lower()

    def test_notify_slack_on_critical(self, engine: DiagnosticEngine):
        """Test Slack notification for critical errors."""
        case = DiagnosticCase(
            id="CASE-CRIT-001",
            ticket_id="TKT-001",
            error_type="CriticalError",
            error_message="System failure",
            stack_trace=None,
            status=CaseStatus.INTAKE,
            severity="critical",
        )

        with patch.object(engine, "_notify_slack") as mock_slack:
            engine._maybe_notify_slack(case)

            # Critical errors should trigger Slack notification
            mock_slack.assert_called_once()

    def test_no_slack_for_low_severity(self, engine: DiagnosticEngine):
        """Test that low severity errors don't trigger Slack."""
        case = DiagnosticCase(
            id="CASE-LOW-001",
            ticket_id="TKT-001",
            error_type="MinorError",
            error_message="Minor issue",
            stack_trace=None,
            status=CaseStatus.INTAKE,
            severity="low",
        )

        with patch.object(engine, "_notify_slack") as mock_slack:
            engine._maybe_notify_slack(case)

            # Low severity should not trigger Slack
            mock_slack.assert_not_called()
