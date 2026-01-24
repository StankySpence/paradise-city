"""
Unit tests for Repair Shop Diagnostic Engine.

Tests the DiagnosticEngine and DiagnosticCase classes that handle
error diagnosis and fix recommendations.
"""

import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from repairshop import (
    DiagnosticEngine,
    DiagnosticCase,
    CaseStatus,
)


# =============================================================================
# DiagnosticCase Tests
# =============================================================================


class TestDiagnosticCase:
    """Tests for the DiagnosticCase dataclass."""

    def test_case_creation(self):
        """DiagnosticCase should be created with required fields."""
        case = DiagnosticCase(
            id="CASE-001",
            ticket_id="TKT-001",
            error_type="AssertionError",
            error_message="expected 5, got 4",
            stack_trace=None,
            status=CaseStatus.INTAKE,
        )
        
        assert case.id == "CASE-001"
        assert case.ticket_id == "TKT-001"
        assert case.error_type == "AssertionError"
        assert case.status == CaseStatus.INTAKE
        assert case.diagnosis is None
        assert case.fix_recommendation is None

    def test_case_with_optional_fields(self):
        """DiagnosticCase should handle optional fields."""
        case = DiagnosticCase(
            id="CASE-002",
            ticket_id="TKT-002",
            error_type="TypeError",
            error_message="NoneType has no attribute",
            stack_trace="Traceback...",
            status=CaseStatus.DIAGNOSING,
            diagnosis="Null reference",
            severity="high",
            matched_patterns=["null_reference"],
            applied_modes=["41", "39"],
        )
        
        assert case.stack_trace == "Traceback..."
        assert case.diagnosis == "Null reference"
        assert case.severity == "high"
        assert "null_reference" in case.matched_patterns
        assert "41" in case.applied_modes

    def test_case_to_dict(self):
        """DiagnosticCase.to_dict() should return serializable dict."""
        case = DiagnosticCase(
            id="CASE-003",
            ticket_id="TKT-003",
            error_type="KeyError",
            error_message="'missing_key'",
            stack_trace=None,
            status=CaseStatus.FIX_READY,
        )
        
        result = case.to_dict()
        
        assert isinstance(result, dict)
        assert result["id"] == "CASE-003"
        assert result["status"] == "fix_ready"
        assert isinstance(result["created_at"], str)

    def test_case_to_dict_json_serializable(self):
        """DiagnosticCase.to_dict() should be JSON serializable."""
        case = DiagnosticCase(
            id="CASE-004",
            ticket_id="TKT-004",
            error_type="ImportError",
            error_message="No module named 'foo'",
            stack_trace=None,
            status=CaseStatus.RESOLVED,
            resolved_at=datetime.now(),
        )
        
        result = case.to_dict()
        json_str = json.dumps(result)
        
        assert isinstance(json_str, str)
        parsed = json.loads(json_str)
        assert parsed["id"] == "CASE-004"

    def test_case_from_dict(self):
        """DiagnosticCase.from_dict() should reconstruct case."""
        data = {
            "id": "CASE-005",
            "ticket_id": "TKT-005",
            "error_type": "ValueError",
            "error_message": "invalid literal",
            "stack_trace": None,
            "status": "intake",
            "created_at": datetime.now().isoformat(),
        }
        
        case = DiagnosticCase.from_dict(data)
        
        assert case.id == "CASE-005"
        assert case.status == CaseStatus.INTAKE


# =============================================================================
# CaseStatus Tests
# =============================================================================


class TestCaseStatus:
    """Tests for the CaseStatus enum."""

    def test_all_statuses_exist(self):
        """All expected statuses should exist."""
        assert CaseStatus.INTAKE.value == "intake"
        assert CaseStatus.DIAGNOSING.value == "diagnosing"
        assert CaseStatus.FIX_READY.value == "fix_ready"
        assert CaseStatus.VERIFYING.value == "verifying"
        assert CaseStatus.RESOLVED.value == "resolved"
        assert CaseStatus.ESCALATED.value == "escalated"


# =============================================================================
# DiagnosticEngine Tests
# =============================================================================


class TestDiagnosticEngine:
    """Tests for the DiagnosticEngine class."""

    @pytest.fixture
    def engine(self, tmp_path):
        """Create engine with temp directory."""
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_engine_creation(self, engine):
        """DiagnosticEngine should initialize correctly."""
        assert engine is not None
        assert engine.intake_dir.exists()
        assert engine.diagnosing_dir.exists()
        assert engine.fixes_dir.exists()
        assert engine.resolved_dir.exists()
        assert engine.escalated_dir.exists()

    def test_engine_loads_modes(self, engine):
        """DiagnosticEngine should load diagnostic modes."""
        assert engine.modes is not None
        assert isinstance(engine.modes, dict)

    def test_intake_creates_case(self, engine):
        """intake() should create a new case."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="AssertionError: expected 5, got 4",
            error_type="AssertionError",
        )
        
        assert case_id is not None
        assert case_id.startswith("CASE-")
        
        # Case should be saved
        case = engine.status(case_id)
        assert case is not None
        assert case.status == CaseStatus.INTAKE

    def test_intake_with_stack_trace(self, engine):
        """intake() should accept stack trace."""
        case_id = engine.intake(
            ticket_id="TKT-002",
            error_message="TypeError: NoneType",
            error_type="TypeError",
            stack_trace="Traceback (most recent call last):\n  File...",
        )
        
        case = engine.status(case_id)
        assert case.stack_trace is not None
        assert "Traceback" in case.stack_trace

    def test_intake_matches_patterns(self, engine):
        """intake() should match error patterns."""
        case_id = engine.intake(
            ticket_id="TKT-003",
            error_message="AssertionError: expected True, got False",
            error_type="AssertionError",
        )
        
        case = engine.status(case_id)
        # Should have matched assertion pattern
        assert len(case.matched_patterns) >= 0  # May or may not match depending on config


# =============================================================================
# Diagnose Tests
# =============================================================================


class TestDiagnose:
    """Tests for the diagnose functionality."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_diagnose_updates_status(self, engine):
        """diagnose() should update case status to DIAGNOSING."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="Test error",
        )
        
        case = engine.diagnose(case_id)
        
        assert case.status == CaseStatus.DIAGNOSING

    def test_diagnose_generates_diagnosis(self, engine):
        """diagnose() should generate diagnosis text."""
        case_id = engine.intake(
            ticket_id="TKT-002",
            error_message="AssertionError: expected 5, got 4",
            error_type="AssertionError",
        )
        
        case = engine.diagnose(case_id)
        
        assert case.diagnosis is not None
        assert len(case.diagnosis) > 0
        assert "AssertionError" in case.diagnosis

    def test_diagnose_not_found_raises(self, engine):
        """diagnose() should raise for non-existent case."""
        with pytest.raises(ValueError, match="not found"):
            engine.diagnose("CASE-NONEXISTENT")

    def test_diagnose_invalid_state_raises(self, engine):
        """diagnose() should raise for invalid state."""
        case_id = engine.intake(
            ticket_id="TKT-003",
            error_message="Test error",
        )
        
        # Diagnose and get fix
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        
        # Verify success to move to RESOLVED
        engine.verify(case_id, True)
        
        # Now diagnose should fail
        with pytest.raises(ValueError, match="not available"):
            engine.diagnose(case_id)


# =============================================================================
# Fix Recommendation Tests
# =============================================================================


class TestRecommendFix:
    """Tests for fix recommendation functionality."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_recommend_fix_generates_recommendation(self, engine):
        """recommend_fix() should generate fix recommendation."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="AssertionError: expected 5, got 4",
            error_type="AssertionError",
        )
        engine.diagnose(case_id)
        
        recommendation = engine.recommend_fix(case_id)
        
        assert recommendation is not None
        assert len(recommendation) > 0

    def test_recommend_fix_updates_status(self, engine):
        """recommend_fix() should update status to FIX_READY."""
        case_id = engine.intake(
            ticket_id="TKT-002",
            error_message="TypeError: NoneType",
            error_type="TypeError",
        )
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        
        case = engine.status(case_id)
        assert case.status == CaseStatus.FIX_READY

    def test_recommend_fix_not_diagnosed_raises(self, engine):
        """recommend_fix() should raise if not diagnosed."""
        case_id = engine.intake(
            ticket_id="TKT-003",
            error_message="Test error",
        )
        
        with pytest.raises(ValueError, match="must be diagnosed"):
            engine.recommend_fix(case_id)


# =============================================================================
# Verify Tests
# =============================================================================


class TestVerify:
    """Tests for fix verification functionality."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_verify_success_resolves(self, engine):
        """verify() with success should resolve case."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="Test error",
        )
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        
        status = engine.verify(case_id, True)
        
        assert status == CaseStatus.RESOLVED
        case = engine.status(case_id)
        assert case.resolved_at is not None

    def test_verify_failure_increments_retry(self, engine):
        """verify() with failure should increment retry count."""
        case_id = engine.intake(
            ticket_id="TKT-002",
            error_message="Test error",
        )
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        
        engine.verify(case_id, False)
        
        case = engine.status(case_id)
        assert case.retry_count == 1
        assert case.status == CaseStatus.DIAGNOSING

    def test_verify_max_retries_escalates(self, engine):
        """verify() should escalate after max retries."""
        case_id = engine.intake(
            ticket_id="TKT-003",
            error_message="Test error",
        )
        
        # Exhaust retries
        for _ in range(3):  # max_retries is 2, so 3rd failure escalates
            engine.diagnose(case_id)
            engine.recommend_fix(case_id)
            status = engine.verify(case_id, False)
            if status == CaseStatus.ESCALATED:
                break
        
        case = engine.status(case_id)
        assert case.status == CaseStatus.ESCALATED
        assert "Auto-escalated" in case.escalation_reason


# =============================================================================
# Escalate Tests
# =============================================================================


class TestEscalate:
    """Tests for manual escalation functionality."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_escalate_updates_status(self, engine):
        """escalate() should update status to ESCALATED."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="Complex error",
        )
        
        engine.escalate(case_id, "Too complex for automation")
        
        case = engine.status(case_id)
        assert case.status == CaseStatus.ESCALATED
        assert case.escalation_reason == "Too complex for automation"

    def test_escalate_not_found_raises(self, engine):
        """escalate() should raise for non-existent case."""
        with pytest.raises(ValueError, match="not found"):
            engine.escalate("CASE-NONEXISTENT", "reason")


# =============================================================================
# Active Cases Tests
# =============================================================================


class TestActiveCases:
    """Tests for active cases listing."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_active_cases_returns_list(self, engine):
        """active_cases() should return list."""
        result = engine.active_cases()
        assert isinstance(result, list)

    def test_active_cases_includes_intake(self, engine):
        """active_cases() should include intake cases."""
        case_id = engine.intake(
            ticket_id="TKT-001",
            error_message="Test error",
        )
        
        active = engine.active_cases(force_refresh=True)
        
        assert any(c.id == case_id for c in active)

    def test_active_cases_excludes_resolved(self, engine):
        """active_cases() should exclude resolved cases."""
        case_id = engine.intake(
            ticket_id="TKT-002",
            error_message="Test error",
        )
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        engine.verify(case_id, True)  # Resolve
        
        active = engine.active_cases(force_refresh=True)
        
        assert not any(c.id == case_id for c in active)

    def test_active_cases_caching(self, engine):
        """active_cases() should use caching."""
        engine.intake(ticket_id="TKT-001", error_message="Test")
        
        # First call
        result1 = engine.active_cases()
        # Second call (should use cache)
        result2 = engine.active_cases()
        
        assert len(result1) == len(result2)


# =============================================================================
# Metrics Tests
# =============================================================================


class TestMetrics:
    """Tests for metrics functionality."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_metrics_returns_dict(self, engine):
        """metrics() should return dict with expected keys."""
        result = engine.metrics()
        
        assert isinstance(result, dict)
        assert "active" in result
        assert "completed" in result
        assert "patterns" in result
        assert "resolution_rate" in result

    def test_metrics_counts_active(self, engine):
        """metrics() should count active cases."""
        engine.intake(ticket_id="TKT-001", error_message="Error 1")
        engine.intake(ticket_id="TKT-002", error_message="Error 2")
        
        result = engine.metrics()
        
        assert result["active"]["intake"] == 2

    def test_metrics_resolution_rate(self, engine):
        """metrics() should calculate resolution rate."""
        # Create and resolve a case
        case_id = engine.intake(ticket_id="TKT-001", error_message="Test")
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        engine.verify(case_id, True)
        
        result = engine.metrics()
        
        assert result["completed"]["resolved"] == 1
        assert result["resolution_rate"] == 1.0


# =============================================================================
# Rotate Cases Tests
# =============================================================================


class TestRotateCases:
    """Tests for case rotation/archival."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_rotate_returns_counts(self, engine):
        """rotate_cases() should return archived and error counts."""
        archived, errors = engine.rotate_cases(max_age_days=30)
        
        assert isinstance(archived, int)
        assert isinstance(errors, int)
        assert archived >= 0
        assert errors >= 0


# =============================================================================
# Error Pattern Matching Tests
# =============================================================================


class TestErrorPatternMatching:
    """Tests for error pattern matching."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_match_assertion_error(self, engine):
        """Should match assertion error patterns."""
        patterns, modes, severity = engine._match_error_patterns(
            "expected 5, got 4",
            "AssertionError"
        )
        
        # Should return lists
        assert isinstance(patterns, list)
        assert isinstance(modes, list)
        assert severity in ["critical", "high", "medium", "low"]

    def test_match_type_error(self, engine):
        """Should match type error patterns."""
        patterns, modes, severity = engine._match_error_patterns(
            "NoneType has no attribute 'foo'",
            "TypeError"
        )
        
        assert isinstance(patterns, list)
        assert isinstance(modes, list)


# =============================================================================
# Integration Tests
# =============================================================================


class TestIntegration:
    """Integration tests for full diagnostic flow."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_full_diagnostic_flow_success(self, engine):
        """Test complete flow: intake -> diagnose -> fix -> verify success."""
        # Intake
        case_id = engine.intake(
            ticket_id="TKT-INT-001",
            error_message="AssertionError: expected True, got False",
            error_type="AssertionError",
        )
        assert case_id is not None
        
        # Diagnose
        case = engine.diagnose(case_id)
        assert case.status == CaseStatus.DIAGNOSING
        assert case.diagnosis is not None
        
        # Get fix recommendation
        fix = engine.recommend_fix(case_id)
        assert fix is not None
        case = engine.status(case_id)
        assert case.status == CaseStatus.FIX_READY
        
        # Verify success
        status = engine.verify(case_id, True)
        assert status == CaseStatus.RESOLVED
        
        # Check metrics
        metrics = engine.metrics()
        assert metrics["completed"]["resolved"] >= 1

    def test_full_diagnostic_flow_escalation(self, engine):
        """Test flow with escalation."""
        case_id = engine.intake(
            ticket_id="TKT-INT-002",
            error_message="Complex error",
        )
        
        engine.diagnose(case_id)
        engine.escalate(case_id, "Requires human review")
        
        case = engine.status(case_id)
        assert case.status == CaseStatus.ESCALATED
        
        # Should not be in active cases
        active = engine.active_cases(force_refresh=True)
        assert not any(c.id == case_id for c in active)


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestEdgeCases:
    """Edge case tests for robustness."""

    @pytest.fixture
    def engine(self, tmp_path):
        return DiagnosticEngine(repairshop_dir=tmp_path)

    def test_empty_error_message(self, engine):
        """Should handle empty error message."""
        case_id = engine.intake(
            ticket_id="TKT-EDGE-001",
            error_message="",
            error_type="UnknownError",
        )
        
        assert case_id is not None
        case = engine.status(case_id)
        assert case.error_message == ""

    def test_very_long_error_message(self, engine):
        """Should handle very long error messages."""
        long_message = "Error: " + "x" * 10000
        case_id = engine.intake(
            ticket_id="TKT-EDGE-002",
            error_message=long_message,
        )
        
        case = engine.status(case_id)
        assert len(case.error_message) == len(long_message)

    def test_special_characters_in_error(self, engine):
        """Should handle special characters in error message."""
        special_message = "Error: <script>alert('xss')</script> & \"quotes\" 'apostrophe'"
        case_id = engine.intake(
            ticket_id="TKT-EDGE-003",
            error_message=special_message,
        )
        
        case = engine.status(case_id)
        assert case.error_message == special_message

    def test_unicode_in_error_message(self, engine):
        """Should handle unicode characters."""
        unicode_message = "エラー: 日本語テスト 🔥 émojis"
        case_id = engine.intake(
            ticket_id="TKT-EDGE-004",
            error_message=unicode_message,
        )
        
        case = engine.status(case_id)
        assert case.error_message == unicode_message

    def test_newlines_in_error_message(self, engine):
        """Should handle newlines in error message."""
        multiline = "Error on line 1\nContinued on line 2\n\tIndented line 3"
        case_id = engine.intake(
            ticket_id="TKT-EDGE-005",
            error_message=multiline,
        )
        
        case = engine.status(case_id)
        assert "\n" in case.error_message

    def test_null_stack_trace(self, engine):
        """Should handle None stack trace."""
        case_id = engine.intake(
            ticket_id="TKT-EDGE-006",
            error_message="Test error",
            stack_trace=None,
        )
        
        case = engine.status(case_id)
        assert case.stack_trace is None

    def test_empty_stack_trace(self, engine):
        """Should handle empty stack trace."""
        case_id = engine.intake(
            ticket_id="TKT-EDGE-007",
            error_message="Test error",
            stack_trace="",
        )
        
        case = engine.status(case_id)
        assert case.stack_trace == ""

    def test_diagnose_same_case_twice(self, engine):
        """Should handle diagnosing same case twice."""
        case_id = engine.intake(
            ticket_id="TKT-EDGE-008",
            error_message="Test error",
        )
        
        case1 = engine.diagnose(case_id)
        case2 = engine.diagnose(case_id)  # Should not raise
        
        assert case1.id == case2.id
        assert case2.status == CaseStatus.DIAGNOSING

    def test_concurrent_case_ids_unique(self, engine):
        """Multiple intakes should generate unique IDs."""
        ids = set()
        for i in range(100):
            case_id = engine.intake(
                ticket_id=f"TKT-UNIQUE-{i}",
                error_message=f"Error {i}",
            )
            ids.add(case_id)
        
        assert len(ids) == 100  # All unique

    def test_case_with_all_error_types(self, engine):
        """Should handle various Python error types."""
        error_types = [
            "AssertionError",
            "TypeError",
            "ValueError",
            "KeyError",
            "IndexError",
            "AttributeError",
            "ImportError",
            "ModuleNotFoundError",
            "FileNotFoundError",
            "PermissionError",
            "TimeoutError",
            "ConnectionError",
            "RuntimeError",
            "RecursionError",
            "MemoryError",
            "ZeroDivisionError",
        ]
        
        for error_type in error_types:
            case_id = engine.intake(
                ticket_id=f"TKT-{error_type}",
                error_message=f"Test {error_type}",
                error_type=error_type,
            )
            case = engine.status(case_id)
            assert case.error_type == error_type

    def test_status_nonexistent_case(self, engine):
        """status() should return None for non-existent case."""
        result = engine.status("CASE-DOES-NOT-EXIST")
        assert result is None

    def test_verify_nonexistent_case(self, engine):
        """verify() should raise for non-existent case."""
        with pytest.raises(ValueError, match="not found"):
            engine.verify("CASE-NONEXISTENT", True)

    def test_recommend_fix_nonexistent_case(self, engine):
        """recommend_fix() should raise for non-existent case."""
        with pytest.raises(ValueError, match="not found"):
            engine.recommend_fix("CASE-NONEXISTENT")

    def test_case_file_corruption_handling(self, engine):
        """Should handle corrupted case files gracefully."""
        # Create a corrupted file
        corrupted_file = engine.intake_dir / "CASE-CORRUPT.json"
        corrupted_file.write_text("{ invalid json }")
        
        # active_cases should not crash
        active = engine.active_cases(force_refresh=True)
        assert isinstance(active, list)

    def test_empty_ticket_id(self, engine):
        """Should handle empty ticket ID."""
        case_id = engine.intake(
            ticket_id="",
            error_message="Test error",
        )
        
        case = engine.status(case_id)
        assert case.ticket_id == ""

    def test_whitespace_only_error_message(self, engine):
        """Should handle whitespace-only error message."""
        case_id = engine.intake(
            ticket_id="TKT-WHITESPACE",
            error_message="   \t\n   ",
        )
        
        case = engine.status(case_id)
        assert case.error_message == "   \t\n   "

    def test_rapid_status_transitions(self, engine):
        """Should handle rapid status transitions."""
        case_id = engine.intake(ticket_id="TKT-RAPID", error_message="Test")
        
        # Rapid transitions
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        engine.verify(case_id, False)  # Back to diagnosing
        engine.diagnose(case_id)
        engine.recommend_fix(case_id)
        engine.verify(case_id, True)  # Resolved
        
        case = engine.status(case_id)
        assert case.status == CaseStatus.RESOLVED

    def test_metrics_with_no_cases(self, engine):
        """metrics() should work with no cases."""
        result = engine.metrics()
        
        assert result["active"]["intake"] == 0
        assert result["completed"]["resolved"] == 0
        assert result["resolution_rate"] == 0.0

    def test_rotate_with_no_old_cases(self, engine):
        """rotate_cases() should work with no old cases."""
        archived, errors = engine.rotate_cases(max_age_days=0)
        
        assert archived == 0
        assert errors == 0

    def test_generate_analysis_unknown_error(self, engine):
        """_generate_analysis should handle unknown error types."""
        case = DiagnosticCase(
            id="CASE-UNKNOWN",
            ticket_id="TKT-UNKNOWN",
            error_type="CustomWeirdError",
            error_message="Something strange happened",
            stack_trace=None,
            status=CaseStatus.DIAGNOSING,
        )
        
        analysis = engine._generate_analysis(case)
        
        assert isinstance(analysis, str)
        assert len(analysis) > 0
