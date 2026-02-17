#!/usr/bin/env python3
"""
Shadow Worker Tests - P1 ticket verification.

Tests the full shadow lifecycle:
1. Should-shadow priority gating (P0/P1 always, P2 sampled, P3+ never)
2. Assign → Record → Compare workflow
3. Divergence detection and threshold alerting
4. Grid event publishing
5. File persistence across status transitions
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from testtrack.shadow import (
    DIVERGENCE_THRESHOLD,
    ShadowManager,
    ShadowStatus,
)

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture(autouse=True)
def _mock_grid():
    """Prevent grid import cascade (controltower.registry uses Python 3.10+ syntax)."""
    mock_grid = MagicMock()
    with patch("testtrack.shadow.get_grid", return_value=mock_grid):
        yield mock_grid


@pytest.fixture
def manager(tmp_path):
    """ShadowManager with isolated temp storage."""
    with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
        mgr = ShadowManager()
        yield mgr


@pytest.fixture
def p1_ticket():
    return {"ticket_id": "TKT-P1-001", "priority": "P1", "description": "Critical auth bypass"}


@pytest.fixture
def p2_ticket():
    return {"ticket_id": "TKT-P2-042", "priority": "P2", "description": "Minor UI glitch"}


@pytest.fixture
def p3_ticket():
    return {"ticket_id": "TKT-P3-099", "priority": "P3", "description": "Docs typo"}


# =============================================================================
# Test: Priority Gating
# =============================================================================


class TestPriorityGating:
    def test_p0_always_shadowed(self, manager):
        assert manager.should_shadow({"priority": "P0"}) is True

    def test_p1_always_shadowed(self, manager, p1_ticket):
        assert manager.should_shadow(p1_ticket) is True

    def test_p2_sometimes_shadowed(self, manager, p2_ticket):
        """P2 tickets are sampled at 20% — run enough to see at least one True."""
        results = [manager.should_shadow(p2_ticket) for _ in range(100)]
        assert any(results), "P2 should occasionally get shadows"
        assert not all(results), "P2 should not always get shadows"

    def test_p3_never_shadowed(self, manager, p3_ticket):
        results = [manager.should_shadow(p3_ticket) for _ in range(50)]
        assert not any(results), "P3 should never get shadows"


# =============================================================================
# Test: Full Shadow Lifecycle (P1 Ticket)
# =============================================================================


class TestP1ShadowLifecycle:
    def test_assign_creates_pending_task(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow(
                "TKT-P1-001", "Original output: found 3 vulnerabilities"
            )

        assert shadow_id.startswith("SHADOW-")
        task = manager.get_shadow(shadow_id)
        assert task is not None
        assert task.status == ShadowStatus.PENDING
        assert task.ticket_id == "TKT-P1-001"

    def test_start_transitions_to_running(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow("TKT-P1-001", "Original output")
            assert manager.start_shadow(shadow_id) is True

        task = manager.active_shadows[shadow_id]
        assert task.status == ShadowStatus.RUNNING

    def test_record_output_transitions_to_completed(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow("TKT-P1-001", "Original output")
            manager.start_shadow(shadow_id)
            assert manager.record_shadow_output(shadow_id, "Shadow output") is True

        task = manager.active_shadows[shadow_id]
        assert task.status == ShadowStatus.COMPLETED
        assert task.shadow_output == "Shadow output"
        assert task.completed_at is not None

    def test_compare_matched_outputs(self, manager, tmp_path):
        """Similar outputs → MATCHED status, low divergence."""
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow(
                "TKT-P1-001", "Found 3 SQL injection vulnerabilities in auth module."
            )
            manager.record_shadow_output(
                shadow_id, "Found 3 SQL injection vulnerabilities in the auth module."
            )
            result = manager.compare(shadow_id)

        assert result["status"] == "matched"
        assert result["divergence_score"] < DIVERGENCE_THRESHOLD

    def test_compare_diverged_outputs(self, manager, tmp_path):
        """Different outputs → DIVERGED status, high divergence."""
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow(
                "TKT-P1-001", "No issues found. Code looks clean and secure."
            )
            manager.record_shadow_output(
                shadow_id,
                "CRITICAL: Found 5 SQL injection points, 2 XSS vectors, and an auth bypass.",
            )
            result = manager.compare(shadow_id)

        assert result["status"] == "diverged"
        assert result["divergence_score"] > DIVERGENCE_THRESHOLD

    def test_full_p1_workflow(self, manager, tmp_path):
        """End-to-end: P1 ticket → assign → start → record → compare."""
        original = """Security Audit Results:
1. SQL injection in login endpoint (HIGH)
2. Missing rate limiting on /api/auth (MEDIUM)
3. Session tokens not rotating (LOW)
Recommendation: Fix items 1 and 2 before deploy."""

        shadow = """Security Review:
1. SQL injection vulnerability in /login (CRITICAL)
2. No rate limiting on authentication endpoints (HIGH)
3. Session fixation risk - tokens don't rotate (MEDIUM)
4. CORS misconfiguration allows credential theft (HIGH)
Recommendation: Block deploy until items 1, 2, and 4 are resolved."""

        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            # Assign
            shadow_id = manager.assign_shadow("TKT-P1-001", original)
            assert shadow_id.startswith("SHADOW-")

            # Start
            manager.start_shadow(shadow_id)

            # Record shadow output
            manager.record_shadow_output(shadow_id, shadow)

            # Compare
            result = manager.compare(shadow_id)

        # Shadow found an extra issue — outputs should diverge
        assert result["status"] == "diverged"
        assert result["divergence_score"] > 0.0
        assert result["details"]["shadow_only_lines"] > 0
        assert "ticket_id" in result
        assert result["ticket_id"] == "TKT-P1-001"


# =============================================================================
# Test: Grid Event Publishing
# =============================================================================


class TestGridEvents:
    def test_assign_publishes_event(self, manager, tmp_path):
        mock_grid = MagicMock()
        with (
            patch("testtrack.shadow.SHADOW_ROOT", tmp_path),
            patch("testtrack.shadow.get_grid", return_value=mock_grid),
        ):
            manager.assign_shadow("TKT-P1-001", "test output")

        mock_grid.publish_sync.assert_called_once()
        call_args = mock_grid.publish_sync.call_args
        assert call_args[0][0] == "shadow.assigned"

    def test_record_publishes_completed_event(self, manager, tmp_path):
        mock_grid = MagicMock()
        with (
            patch("testtrack.shadow.SHADOW_ROOT", tmp_path),
            patch("testtrack.shadow.get_grid", return_value=mock_grid),
        ):
            shadow_id = manager.assign_shadow("TKT-P1-001", "test")
            mock_grid.reset_mock()
            manager.record_shadow_output(shadow_id, "shadow result")

        mock_grid.publish_sync.assert_called_once()
        assert mock_grid.publish_sync.call_args[0][0] == "shadow.completed"

    def test_divergence_publishes_event(self, manager, tmp_path):
        mock_grid = MagicMock()
        with (
            patch("testtrack.shadow.SHADOW_ROOT", tmp_path),
            patch("testtrack.shadow.get_grid", return_value=mock_grid),
        ):
            shadow_id = manager.assign_shadow("TKT-P1-001", "completely different original")
            manager.record_shadow_output(shadow_id, "XXXXXXXXX nothing alike XXXXXXXXX")
            mock_grid.reset_mock()
            manager.compare(shadow_id)

        mock_grid.publish_sync.assert_called_once()
        assert mock_grid.publish_sync.call_args[0][0] == "shadow.divergence"


# =============================================================================
# Test: Persistence
# =============================================================================


class TestPersistence:
    def test_shadow_saved_to_disk(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow("TKT-P1-001", "test")

        pending_dir = tmp_path / "pending"
        files = list(pending_dir.glob("*.json"))
        assert len(files) == 1
        data = json.loads(files[0].read_text())
        assert data["shadow_id"] == shadow_id

    def test_status_transition_moves_file(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            shadow_id = manager.assign_shadow("TKT-P1-001", "test")
            manager.record_shadow_output(shadow_id, "shadow")

        # Should no longer be in pending
        pending_files = (
            list((tmp_path / "pending").glob("*.json")) if (tmp_path / "pending").exists() else []
        )
        completed_files = list((tmp_path / "completed").glob("*.json"))
        assert len(pending_files) == 0
        assert len(completed_files) == 1


# =============================================================================
# Test: Divergence Math
# =============================================================================


class TestDivergenceMath:
    def test_identical_outputs_zero_divergence(self, manager):
        score = manager._calculate_divergence("hello world", "hello world")
        assert score == 0.0

    def test_empty_outputs_zero_divergence(self, manager):
        score = manager._calculate_divergence("", "")
        assert score == 0.0

    def test_one_empty_full_divergence(self, manager):
        score = manager._calculate_divergence("hello", "")
        assert score == 1.0

    def test_completely_different_high_divergence(self, manager):
        score = manager._calculate_divergence("aaa bbb ccc", "xxx yyy zzz")
        assert score > 0.5


# =============================================================================
# Test: Stats
# =============================================================================


class TestStats:
    def test_stats_empty(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            stats = manager.stats()

        assert stats["active"] == 0
        assert stats["total_divergences"] == 0
        assert stats["total_matches"] == 0

    def test_stats_after_workflow(self, manager, tmp_path):
        with patch("testtrack.shadow.SHADOW_ROOT", tmp_path):
            sid = manager.assign_shadow("TKT-1", "original")
            manager.record_shadow_output(sid, "original")  # Same → matched
            manager.compare(sid)
            stats = manager.stats()

        assert stats["total_matches"] >= 1
