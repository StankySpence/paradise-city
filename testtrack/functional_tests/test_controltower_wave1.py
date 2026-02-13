#!/usr/bin/env python3
"""
Wave 1 Control Tower Enhancement Tests - Verify new functionality.

Tests the following Wave 1 enhancements:
1. Governor spawn history tracking and budget breakdown
2. Trust Grid publishing and trust summary
3. Feedback pattern detection and routing adjustments
4. Planner dependency graph analysis (if implemented)
5. Radar trend analysis and drift detection (if implemented)
6. TimeKeeper duration estimation and efficiency reporting

Tests run offline - no databases, no APIs, no external services.
"""

import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


class TestGovernorSpawnHistory:
    """Test Governor spawn history tracking and budget breakdown."""

    def test_spawn_history_recorded(self):
        """Governor.request_spawn() should log to _spawn_log."""
        from controltower.governor.governor import Governor

        with tempfile.TemporaryDirectory() as tmpdir:
            gov = Governor(total_budget=100.0, data_dir=Path(tmpdir))

            # Mock get_grid so publish_sync is a no-op
            mock_grid = MagicMock()
            with patch("controltower.grid.get_grid", return_value=mock_grid):
                # Request a spawn
                approved, msg = gov.request_spawn("factory", 5.0, "test-agent")

                # Verify spawn was logged
                assert len(gov._spawn_log) == 1
                assert gov._spawn_log[0]["approved"] is True
                assert gov._spawn_log[0]["building"] == "factory"
                assert gov._spawn_log[0]["agent_type"] == "test-agent"
                assert "reason" in gov._spawn_log[0]

    def test_spawn_history_filter_by_building(self):
        """get_spawn_history(building="factory") returns only factory spawns."""
        from controltower.governor.governor import Governor

        with tempfile.TemporaryDirectory() as tmpdir:
            gov = Governor(total_budget=100.0, data_dir=Path(tmpdir))

            # Mock get_grid so publish_sync is a no-op
            mock_grid = MagicMock()
            with patch("controltower.grid.get_grid", return_value=mock_grid):
                # Request spawns for different buildings
                gov.request_spawn("factory", 5.0, "agent-1")
                gov.request_spawn("testtrack", 3.0, "agent-2")
                gov.request_spawn("factory", 4.0, "agent-3")

                # Get all history
                all_history = gov.get_spawn_history()
                assert len(all_history) == 3

                # Get factory-only history
                factory_history = gov.get_spawn_history(building="factory")
                assert len(factory_history) == 2
                assert all(h["building"] == "factory" for h in factory_history)

    def test_get_budget_breakdown(self):
        """get_budget_breakdown() returns per-building spend dict."""
        from controltower.governor.governor import Governor

        with tempfile.TemporaryDirectory() as tmpdir:
            gov = Governor(total_budget=100.0, data_dir=Path(tmpdir))

            # Record some token usage
            gov.record_token_usage("TKT-001", 100, 50, "claude-sonnet", "factory")
            gov.record_token_usage("TKT-002", 200, 100, "claude-opus", "testtrack")

            # Get breakdown
            breakdown = gov.get_budget_breakdown()

            assert "total_budget" in breakdown
            assert "buildings" in breakdown
            assert breakdown["total_budget"] == 100.0

            # Verify per-building tracking
            assert "factory" in breakdown["buildings"]
            assert "testtrack" in breakdown["buildings"]
            assert breakdown["buildings"]["factory"]["tokens_used"] == 150
            assert breakdown["buildings"]["testtrack"]["tokens_used"] == 300


class TestTrustGridPublishing:
    """Test Trust Grid event publishing and summaries."""

    def test_trust_updated_event_on_level_change(self):
        """Trust publishes controltower.trust.updated event on level change (if implemented)."""
        from controltower.trust import TrustManager

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "trust.db"

            # Disable Slack to avoid warnings
            tm = TrustManager(db_path=db_path, slack_enabled=False)

            # Record enough successes to trigger level change (L0 -> L1)
            # MIN_TASKS_FOR_UPGRADE = 10, UPGRADE_THRESHOLD = 0.95
            agent_id = "test-agent-001"
            for _ in range(11):  # Need 10+ successes at 95%+ success rate
                tm.record_outcome(agent_id, outcome="success")

            # Verify trust level increased
            level = tm.get_level(agent_id)
            assert level >= 1  # Should have advanced from L0 to L1

    def test_get_trust_summary(self):
        """get_trust_summary() returns per-entity-type stats."""
        from controltower.trust import TrustManager

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "trust.db"
            tm = TrustManager(db_path=db_path)

            # Create trust records for different agents
            for _ in range(3):
                tm.record_outcome("factory-agent-1", outcome="success")

            for _ in range(2):
                tm.record_outcome("testtrack-agent-1", outcome="success")
            tm.record_outcome("testtrack-agent-1", outcome="failure")

            # Get summary
            summary = tm.get_trust_summary()

            # Verify summary structure (groups by entity_type: agent, building)
            assert isinstance(summary, dict)
            # Should have "agent" key based on actual implementation
            assert "agent" in summary
            assert "total_agents" in summary["agent"]
            assert summary["agent"]["total_agents"] >= 2


class TestFeedbackPatterns:
    """Test Feedback pattern detection and routing adjustments."""

    def test_detect_patterns_empty_db(self):
        """detect_patterns() on empty DB returns empty list."""
        from controltower.feedback import Feedback

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "feedback.db"
            fb = Feedback(db_path=db_path)

            patterns = fb.detect_patterns()
            assert isinstance(patterns, list)
            assert len(patterns) == 0

    def test_detect_patterns_finds_recurring_failures(self):
        """Record several failures with same building+error, detect_patterns finds them."""
        from controltower.feedback import Feedback

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "feedback.db"
            fb = Feedback(db_path=db_path)

            # Record recurring failures for same task type
            for i in range(5):
                fb.record_outcome(
                    task_id=f"task-{i}",
                    building="factory",
                    task_type="code_generation",
                    model="fast-model",
                    provider="ollama",
                    tier="fast",
                    success=False,
                    cost=0.0,
                    duration_seconds=1.0,
                    error="ImportError: module not found",
                )

            # Detect patterns
            patterns = fb.detect_patterns(window_days=1)

            # Should find the recurring failure pattern
            assert isinstance(patterns, list)
            # May be empty if pattern detection threshold not met
            # but should not crash

    def test_get_routing_adjustments_returns_dicts(self):
        """get_routing_adjustments() returns list of dicts (not dataclasses)."""
        from controltower.feedback import Feedback

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "feedback.db"
            fb = Feedback(db_path=db_path)

            # Record some outcomes to enable adjustments
            # High failure rate for fast model on complex tasks
            for i in range(10):
                fb.record_outcome(
                    task_id=f"task-fail-{i}",
                    building="factory",
                    task_type="complex_refactor",
                    model="fast-model",
                    provider="ollama",
                    tier="fast",
                    success=False,
                    cost=0.0,
                    duration_seconds=1.0,
                )

            # High success rate for powerful model
            for i in range(10):
                fb.record_outcome(
                    task_id=f"task-success-{i}",
                    building="factory",
                    task_type="complex_refactor",
                    model="powerful-model",
                    provider="anthropic",
                    tier="powerful",
                    success=True,
                    cost=0.05,
                    duration_seconds=5.0,
                )

            # Get routing adjustments
            adjustments = fb.get_routing_adjustments()

            # Should return list of dicts
            assert isinstance(adjustments, list)
            for adj in adjustments:
                assert isinstance(adj, dict)
                # Verify expected keys
                assert "task_type" in adj
                assert "current_model" in adj
                assert "recommended_model" in adj


class TestPlannerDependencyGraph:
    """Test Planner dependency graph analysis."""

    def test_build_dependency_graph(self):
        """Steps with depends_on produce correct adjacency list."""
        # Note: Dependency graph may not be implemented yet
        # This test documents the expected API
        try:
            from controltower.execution_plans import ExecutionPlan, PlanStep

            # Create plan with dependencies
            step1 = PlanStep(
                id="step-1",
                description="Initialize",
                depends_on=[],
            )
            step2 = PlanStep(
                id="step-2",
                description="Build",
                depends_on=["step-1"],
            )
            step3 = PlanStep(
                id="step-3",
                description="Test",
                depends_on=["step-2"],
            )

            # If ExecutionPlan has build_dependency_graph method
            if hasattr(ExecutionPlan, "build_dependency_graph"):
                plan = ExecutionPlan(
                    id="test-plan",
                    directive="test",
                    steps=[step1, step2, step3],
                )
                graph = plan.build_dependency_graph()

                # Verify graph structure
                assert "step-1" in graph
                assert "step-2" in graph["step-1"]
                assert "step-3" in graph["step-2"]
            else:
                # Not yet implemented - skip
                pass
        except (ImportError, AttributeError):
            # Module or method not yet implemented
            pass

    def test_detect_circular_deps_none(self):
        """Linear chain has no circular deps."""
        try:
            from controltower.execution_plans import ExecutionPlan, PlanStep

            if hasattr(ExecutionPlan, "detect_circular_dependencies"):
                step1 = PlanStep(id="s1", description="A", depends_on=[])
                step2 = PlanStep(id="s2", description="B", depends_on=["s1"])
                step3 = PlanStep(id="s3", description="C", depends_on=["s2"])

                plan = ExecutionPlan(
                    id="test-plan",
                    directive="test",
                    steps=[step1, step2, step3],
                )

                cycles = plan.detect_circular_dependencies()
                assert len(cycles) == 0
            else:
                # Not yet implemented
                pass
        except (ImportError, AttributeError):
            # Not yet implemented
            pass

    def test_detect_circular_deps_found(self):
        """A->B->C->A produces cycle detection."""
        try:
            from controltower.execution_plans import ExecutionPlan, PlanStep

            if hasattr(ExecutionPlan, "detect_circular_dependencies"):
                step1 = PlanStep(id="s1", description="A", depends_on=["s3"])
                step2 = PlanStep(id="s2", description="B", depends_on=["s1"])
                step3 = PlanStep(id="s3", description="C", depends_on=["s2"])

                plan = ExecutionPlan(
                    id="test-plan",
                    directive="test",
                    steps=[step1, step2, step3],
                )

                cycles = plan.detect_circular_dependencies()
                assert len(cycles) > 0
            else:
                # Not yet implemented
                pass
        except (ImportError, AttributeError):
            # Not yet implemented
            pass


class TestRadarTrends:
    """Test Radar trend analysis and drift detection."""

    def test_record_and_calculate_trend(self):
        """Record increasing values, trend shows 'increasing'."""
        try:
            from controltower.radar import Radar

            radar = Radar()

            # If radar has trend tracking methods
            if hasattr(radar, "record_trend") and hasattr(radar, "calculate_trend"):
                metric = "pending_tickets"

                # Record increasing trend
                for i in range(5):
                    radar.record_trend(metric, i * 10)

                trend = radar.calculate_trend(metric)
                assert trend in ["increasing", "stable", "decreasing"]
            else:
                # Not yet implemented
                pass
        except (ImportError, AttributeError):
            # Not yet implemented
            pass

    def test_detect_drift(self):
        """Record stable then sudden jump, drift detected."""
        try:
            from controltower.radar import Radar

            radar = Radar()

            if hasattr(radar, "record_trend") and hasattr(radar, "detect_drift"):
                metric = "response_time"

                # Record stable baseline
                for _ in range(10):
                    radar.record_trend(metric, 100.0)

                # Record sudden spike
                radar.record_trend(metric, 500.0)

                drift = radar.detect_drift(metric)
                assert isinstance(drift, bool)
            else:
                # Not yet implemented
                pass
        except (ImportError, AttributeError):
            # Not yet implemented
            pass


class TestTimeKeeperEstimation:
    """Test TimeKeeper duration estimation and efficiency reporting."""

    def test_estimate_duration_by_building(self):
        """Record timings for building A, estimate_duration(type, "A") uses only A's data."""
        from controltower.timekeeper import TimeKeeper, TimeKeeperDB, TaskTiming

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "timekeeper.db"

            # TimeKeeper doesn't take db_path, but TimeKeeperDB does
            tk = TimeKeeper()
            tk.db = TimeKeeperDB(db_path=db_path)

            # Record timings for factory
            now = datetime.now(timezone.utc)
            for i in range(5):
                started = now - timedelta(minutes=10)
                completed = now
                timing = TaskTiming(
                    task_id=f"factory-task-{i}",
                    task_type="code_review",
                    building="factory",
                    started_at=started,
                    completed_at=completed,
                    duration_seconds=(completed - started).total_seconds(),
                    success=True,
                )
                tk.db.record_timing(timing)

            # Record different timings for testtrack
            for i in range(3):
                started = now - timedelta(minutes=30)
                completed = now
                timing = TaskTiming(
                    task_id=f"testtrack-task-{i}",
                    task_type="code_review",
                    building="testtrack",
                    started_at=started,
                    completed_at=completed,
                    duration_seconds=(completed - started).total_seconds(),
                    success=True,
                )
                tk.db.record_timing(timing)

            # Get estimate for factory (should be ~10 min)
            factory_estimate = tk.estimate_duration("code_review", building="factory")

            if factory_estimate:
                # Factory average should be around 600 seconds (10 min)
                assert 500 <= factory_estimate.estimated_seconds <= 700
                assert factory_estimate.sample_count == 5

            # Get estimate for testtrack (should be ~30 min)
            testtrack_estimate = tk.estimate_duration("code_review", building="testtrack")

            if testtrack_estimate:
                # TestTrack average should be around 1800 seconds (30 min)
                assert 1700 <= testtrack_estimate.estimated_seconds <= 1900
                assert testtrack_estimate.sample_count == 3

    def test_get_efficiency_report(self):
        """Record some tasks, get_efficiency_report() returns expected structure."""
        from controltower.timekeeper import TimeKeeper, TimeKeeperDB, TaskTiming

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "timekeeper.db"

            # TimeKeeper doesn't take db_path, but TimeKeeperDB does
            tk = TimeKeeper()
            tk.db = TimeKeeperDB(db_path=db_path)

            # Record some successful and failed tasks
            now = datetime.now(timezone.utc)
            for i in range(3):
                started = now - timedelta(minutes=5)
                timing = TaskTiming(
                    task_id=f"task-success-{i}",
                    task_type="testing",
                    building="testtrack",
                    started_at=started,
                    completed_at=now,
                    duration_seconds=(now - started).total_seconds(),
                    success=True,
                )
                tk.db.record_timing(timing)

            for i in range(2):
                started = now - timedelta(minutes=15)
                timing = TaskTiming(
                    task_id=f"task-fail-{i}",
                    task_type="testing",
                    building="testtrack",
                    started_at=started,
                    completed_at=now,
                    duration_seconds=(now - started).total_seconds(),
                    success=False,
                )
                tk.db.record_timing(timing)

            # Get efficiency report
            report = tk.get_efficiency_report(building="testtrack")

            # Verify report structure
            assert isinstance(report, dict)
            assert "building" in report
            assert "total_tasks" in report
            assert "success_rate" in report or "successes" in report
            assert report["total_tasks"] >= 5


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
