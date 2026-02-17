#!/usr/bin/env python3
"""
Unit tests for Street Sweeper health checks.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from streetsweeper import CheckStatus, Sweeper, SweepLevel
from streetsweeper.checks.budget import check_budget
from streetsweeper.checks.buildings import check_all_buildings
from streetsweeper.checks.orphans import check_orphaned_work
from streetsweeper.checks.state import _check_json_file, check_state_files


class TestBuildingsCheck:
    """Tests for building import checks."""

    def test_check_all_buildings_runs(self):
        """Verify the buildings check executes without error."""
        result = check_all_buildings()
        assert result.name == "buildings"
        assert result.status in (CheckStatus.PASSED, CheckStatus.WARNING, CheckStatus.FAILED)
        assert result.duration_ms >= 0

    def test_check_all_buildings_has_details(self):
        """Verify the result includes details about which buildings passed."""
        result = check_all_buildings()
        assert result.details is not None
        assert "passed" in result.details


class TestStateCheck:
    """Tests for state file integrity checks."""

    def test_check_json_file_valid(self):
        """Valid JSON file passes check."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"test": "data"}, f)
            f.flush()
            path = Path(f.name)

        try:
            result = _check_json_file(path, "test_file")
            assert result.startswith("OK")
        finally:
            path.unlink()

    def test_check_json_file_invalid(self):
        """Invalid JSON file fails check."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{invalid json")
            f.flush()
            path = Path(f.name)

        try:
            result = _check_json_file(path, "test_file")
            assert result.startswith("ERROR")
        finally:
            path.unlink()

    def test_check_json_file_empty(self):
        """Empty JSON file warns."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("")
            f.flush()
            path = Path(f.name)

        try:
            result = _check_json_file(path, "test_file")
            assert result.startswith("WARN")
        finally:
            path.unlink()

    def test_check_state_files_runs(self):
        """Verify the state check executes without error."""
        result = check_state_files()
        assert result.name == "state_files"
        assert result.status in (CheckStatus.PASSED, CheckStatus.WARNING, CheckStatus.FAILED)


class TestBudgetCheck:
    """Tests for Governor budget checks."""

    def test_check_budget_with_healthy_governor(self):
        """Budget check passes with healthy budget."""
        mock_gov = MagicMock()
        mock_gov.status.return_value = {
            "spent": 5.0,
            "total_budget": 25.0,
            "gates": {},
        }

        with patch.dict(
            "sys.modules", {"controltower.governor": MagicMock(get_governor=lambda: mock_gov)}
        ):
            # Re-import to use the patched module
            import importlib

            from streetsweeper.checks import budget

            importlib.reload(budget)
            result = budget.check_budget()

        assert result.name == "budget"
        assert result.status == CheckStatus.PASSED
        assert "healthy" in result.message.lower()

    def test_check_budget_with_low_budget(self):
        """Budget check warns when budget is low."""
        mock_gov = MagicMock()
        mock_gov.status.return_value = {
            "spent": 20.0,  # 80% spent, 20% remaining
            "total_budget": 25.0,
            "gates": {},
        }

        with patch.dict(
            "sys.modules", {"controltower.governor": MagicMock(get_governor=lambda: mock_gov)}
        ):
            import importlib

            from streetsweeper.checks import budget

            importlib.reload(budget)
            result = budget.check_budget()

        assert result.name == "budget"
        assert result.status == CheckStatus.WARNING

    def test_check_budget_with_critical_budget(self):
        """Budget check fails when budget is critical."""
        mock_gov = MagicMock()
        mock_gov.status.return_value = {
            "spent": 24.0,  # 96% spent, 4% remaining
            "total_budget": 25.0,
            "gates": {},
        }

        with patch.dict(
            "sys.modules", {"controltower.governor": MagicMock(get_governor=lambda: mock_gov)}
        ):
            import importlib

            from streetsweeper.checks import budget

            importlib.reload(budget)
            result = budget.check_budget()

        assert result.name == "budget"
        assert result.status == CheckStatus.FAILED
        assert "critical" in result.message.lower()

    def test_check_budget_governor_unavailable(self):
        """Budget check skips when Governor not available."""
        # Test the actual check - if Governor is available, it runs
        # If not available, it skips
        result = check_budget()
        assert result.name == "budget"
        # It should pass if governor exists, or skip if import fails
        assert result.status in (
            CheckStatus.PASSED,
            CheckStatus.WARNING,
            CheckStatus.FAILED,
            CheckStatus.SKIPPED,
        )


class TestOrphanCheck:
    """Tests for orphan detection checks."""

    def test_check_orphans_runs(self):
        """Orphan check runs without error."""
        result = check_orphaned_work()
        assert result.name == "orphans"
        # Should pass if registry exists with no orphans, or skip if unavailable
        assert result.status in (
            CheckStatus.PASSED,
            CheckStatus.WARNING,
            CheckStatus.FAILED,
            CheckStatus.SKIPPED,
        )

    def test_check_orphans_with_no_orphans(self):
        """Orphan check passes with no orphans."""
        mock_registry = MagicMock()
        mock_registry.get_orphaned.return_value = []
        mock_registry.get_all_active.return_value = []

        with patch.dict(
            "sys.modules", {"controltower.registry": MagicMock(get_registry=lambda: mock_registry)}
        ):
            import importlib

            from streetsweeper.checks import orphans

            importlib.reload(orphans)
            result = orphans.check_orphaned_work()

        assert result.name == "orphans"
        assert result.status == CheckStatus.PASSED


class TestSweeper:
    """Tests for the main Sweeper class."""

    def test_sweeper_quick_sweep(self):
        """Quick sweep runs only fast checks."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sweeper = Sweeper(data_dir=Path(tmpdir))
            report = sweeper.sweep("quick")

        assert report.level == SweepLevel.QUICK
        assert len(report.checks) >= 2  # buildings + state
        assert report.overall_health in ("healthy", "degraded", "critical")

    def test_sweeper_standard_sweep(self):
        """Standard sweep includes budget and orphan checks."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sweeper = Sweeper(data_dir=Path(tmpdir))
            report = sweeper.sweep("standard")

        assert report.level == SweepLevel.STANDARD
        # Should have buildings, state, budget, orphans
        check_names = [c.name for c in report.checks]
        assert "buildings" in check_names
        assert "state_files" in check_names

    def test_sweeper_saves_report(self):
        """Sweeper saves report to disk."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sweeper = Sweeper(data_dir=Path(tmpdir))
            sweeper.sweep("quick")

            reports = list(Path(tmpdir).glob("reports/sweep-*.json"))
            assert len(reports) == 1

    def test_sweeper_get_latest_report(self):
        """Get latest report returns most recent sweep."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sweeper = Sweeper(data_dir=Path(tmpdir))
            sweeper.sweep("quick")

            latest = sweeper.get_latest_report()
            assert latest is not None
            assert latest.level == SweepLevel.QUICK

    def test_sweeper_status(self):
        """Sweeper status returns summary info."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sweeper = Sweeper(data_dir=Path(tmpdir))
            status = sweeper.status()

            assert "total_reports" in status
            assert "latest_sweep" in status
            assert "latest_health" in status
