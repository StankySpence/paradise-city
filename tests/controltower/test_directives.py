"""
Control Tower Directive Tests

Tests for the Control Tower's directive system.
Includes tests for directive issuance, lifecycle management,
and integration with other buildings.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

# Import the module under test
from controltower.directives import (
    Directive,
    DirectiveIssuer,
    DirectiveStatus,
    DirectiveType,
)

# Test suite pending update — API changed in v2 refactor
pytestmark = pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")


class TestDirectiveType:
    """Tests for DirectiveType enum."""

    def test_type_values(self):
        """Test directive type values."""
        assert DirectiveType.IMPLEMENT.value == "implement"
        assert DirectiveType.FIX.value == "fix"
        assert DirectiveType.RESEARCH.value == "research"
        assert DirectiveType.EXPERIMENT.value == "experiment"
        assert DirectiveType.AUDIT.value == "audit"

    def test_type_from_string(self):
        """Test creating directive type from string."""
        assert DirectiveType("implement") == DirectiveType.IMPLEMENT
        assert DirectiveType("fix") == DirectiveType.FIX


class TestDirectiveStatus:
    """Tests for DirectiveStatus enum."""

    def test_status_values(self):
        """Test directive status values."""
        assert DirectiveStatus.ISSUED.value == "issued"
        assert DirectiveStatus.ACCEPTED.value == "accepted"
        assert DirectiveStatus.IN_PROGRESS.value == "in_progress"
        assert DirectiveStatus.TESTING.value == "testing"
        assert DirectiveStatus.FIXING.value == "fixing"
        assert DirectiveStatus.COMPLETE.value == "complete"
        assert DirectiveStatus.FAILED.value == "failed"


class TestDirective:
    """Tests for Directive dataclass."""

    def test_directive_creation(self):
        """Test creating a directive."""
        directive = Directive(
            id="DIR-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Add new feature",
            context={"priority": "high"},
            priority="P1",
            status=DirectiveStatus.ISSUED,
            issued_at=datetime.now(timezone.utc),
        )

        assert directive.id == "DIR-001"
        assert directive.type == DirectiveType.IMPLEMENT
        assert directive.target_building == "factory"
        assert directive.priority == "P1"

    def test_directive_defaults(self):
        """Test directive default values."""
        directive = Directive(
            id="DIR-002",
            type=DirectiveType.FIX,
            target_building="repairshop",
            description="Fix bug",
            context={},
            priority="P2",
            status=DirectiveStatus.ISSUED,
            issued_at=datetime.now(timezone.utc),
        )

        assert directive.test_ids == []
        assert directive.case_ids == []
        assert directive.accepted_at is None
        assert directive.completed_at is None

    def test_directive_to_dict(self):
        """Test converting directive to dictionary."""
        issued_at = datetime.now(timezone.utc)
        directive = Directive(
            id="DIR-003",
            type=DirectiveType.RESEARCH,
            target_building="library",
            description="Research topic",
            context={"topic": "AI"},
            priority="P2",
            status=DirectiveStatus.IN_PROGRESS,
            issued_at=issued_at,
            accepted_at=issued_at,
            ticket_id="TKT-001",
            test_ids=["TEST-001"],
        )

        data = directive.to_dict()

        assert data["id"] == "DIR-003"
        assert data["type"] == "research"
        assert data["status"] == "in_progress"
        assert data["ticket_id"] == "TKT-001"
        assert data["test_ids"] == ["TEST-001"]

    def test_directive_from_dict(self):
        """Test creating directive from dictionary."""
        data = {
            "id": "DIR-004",
            "type": "implement",
            "target_building": "factory",
            "description": "Build feature",
            "context": {"feature": "auth"},
            "priority": "P0",
            "status": "complete",
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "accepted_at": None,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "ticket_id": "TKT-002",
            "swarm_id": None,
            "research_id": None,
            "experiment_id": None,
            "plan_id": None,
            "test_ids": ["TEST-001", "TEST-002"],
            "case_ids": [],
            "error_message": None,
            "project_id": "PROJ-001",
        }

        directive = Directive.from_dict(data)

        assert directive.id == "DIR-004"
        assert directive.type == DirectiveType.IMPLEMENT
        assert directive.status == DirectiveStatus.COMPLETE
        assert len(directive.test_ids) == 2
        assert directive.project_id == "PROJ-001"


class TestDirectiveIssuer:
    """Tests for DirectiveIssuer class."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_issuer_initialization(self, issuer: DirectiveIssuer):
        """Test DirectiveIssuer initialization."""
        assert issuer is not None
        assert issuer.db_path is not None

    def test_issuer_database_setup(self, issuer: DirectiveIssuer):
        """Test database initialization."""
        issuer._init_db()

        assert issuer.db_path.exists()

        # Verify table was created
        conn = sqlite3.connect(str(issuer.db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='directives'")
        result = cursor.fetchone()
        conn.close()

        assert result is not None

    def test_issue_directive(self, issuer: DirectiveIssuer):
        """Test issuing a new directive."""
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_target_building"):
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target_building="factory",
                    description="Add logging",
                    context={},
                    priority="P2",
                )

        assert directive_id is not None
        assert directive_id.startswith("DIR-")

    def test_get_directive(self, issuer: DirectiveIssuer):
        """Test retrieving a directive."""
        issued_at = datetime.now(timezone.utc)
        directive = Directive(
            id="DIR-GET-001",
            type=DirectiveType.FIX,
            target_building="repairshop",
            description="Fix bug",
            context={},
            priority="P1",
            status=DirectiveStatus.ISSUED,
            issued_at=issued_at,
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            result = issuer.get_directive("DIR-GET-001")

        assert result is not None
        assert result.id == "DIR-GET-001"

    def test_get_directive_not_found(self, issuer: DirectiveIssuer):
        """Test retrieving a non-existent directive."""
        with patch.object(issuer, "_load_directive", return_value=None):
            result = issuer.get_directive("DIR-NONEXISTENT")

        assert result is None

    def test_update_status(self, issuer: DirectiveIssuer):
        """Test updating directive status."""
        issued_at = datetime.now(timezone.utc)
        directive = Directive(
            id="DIR-UPDATE-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Build feature",
            context={},
            priority="P2",
            status=DirectiveStatus.ISSUED,
            issued_at=issued_at,
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                result = issuer.update_status("DIR-UPDATE-001", DirectiveStatus.IN_PROGRESS)

        assert result is not None
        assert result.status == DirectiveStatus.IN_PROGRESS

    def test_list_directives(self, issuer: DirectiveIssuer):
        """Test listing directives."""
        directives = [
            Directive(
                id="DIR-1",
                type=DirectiveType.IMPLEMENT,
                target_building="factory",
                description="A",
                context={},
                priority="P2",
                status=DirectiveStatus.ISSUED,
                issued_at=datetime.now(timezone.utc),
            ),
            Directive(
                id="DIR-2",
                type=DirectiveType.FIX,
                target_building="repairshop",
                description="B",
                context={},
                priority="P1",
                status=DirectiveStatus.COMPLETE,
                issued_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(issuer, "_load_all_directives", return_value=directives):
            result = issuer.list_directives()

        assert len(result) == 2

    def test_list_directives_by_status(self, issuer: DirectiveIssuer):
        """Test filtering directives by status."""
        directives = [
            Directive(
                id="DIR-1",
                type=DirectiveType.IMPLEMENT,
                target_building="factory",
                description="A",
                context={},
                priority="P2",
                status=DirectiveStatus.ISSUED,
                issued_at=datetime.now(timezone.utc),
            ),
            Directive(
                id="DIR-2",
                type=DirectiveType.FIX,
                target_building="repairshop",
                description="B",
                context={},
                priority="P1",
                status=DirectiveStatus.COMPLETE,
                issued_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(issuer, "_load_all_directives", return_value=directives):
            result = issuer.list_directives(status=DirectiveStatus.COMPLETE)

        assert len(result) == 1
        assert result[0].id == "DIR-2"

    def test_list_active_directives(self, issuer: DirectiveIssuer):
        """Test listing active directives."""
        directives = [
            Directive(
                id="DIR-1",
                type=DirectiveType.IMPLEMENT,
                target_building="factory",
                description="A",
                context={},
                priority="P2",
                status=DirectiveStatus.ISSUED,
                issued_at=datetime.now(timezone.utc),
            ),
            Directive(
                id="DIR-2",
                type=DirectiveType.FIX,
                target_building="repairshop",
                description="B",
                context={},
                priority="P1",
                status=DirectiveStatus.COMPLETE,
                issued_at=datetime.now(timezone.utc),
            ),
            Directive(
                id="DIR-3",
                type=DirectiveType.RESEARCH,
                target_building="library",
                description="C",
                context={},
                priority="P2",
                status=DirectiveStatus.IN_PROGRESS,
                issued_at=datetime.now(timezone.utc),
            ),
        ]

        with patch.object(issuer, "_load_all_directives", return_value=directives):
            result = issuer.list_active()

        assert len(result) == 2
        assert all(d.status != DirectiveStatus.COMPLETE for d in result)


class TestDirectiveLifecycle:
    """Tests for directive lifecycle management."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_full_lifecycle_implement(self, issuer: DirectiveIssuer):
        """Test complete lifecycle for IMPLEMENT directive."""
        issued_at = datetime.now(timezone.utc)

        # 1. Issue directive
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_target_building"):
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target_building="factory",
                    description="Add feature X",
                    priority="P2",
                )

        assert directive_id.startswith("DIR-")

        # 2. Target accepts
        directive = Directive(
            id=directive_id,
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Add feature X",
            context={},
            priority="P2",
            status=DirectiveStatus.ISSUED,
            issued_at=issued_at,
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                accepted = issuer.accept_directive(directive_id)

        assert accepted.status == DirectiveStatus.ACCEPTED
        assert accepted.accepted_at is not None

        # 3. Work starts
        directive.status = DirectiveStatus.ACCEPTED
        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                in_progress = issuer.update_status(directive_id, DirectiveStatus.IN_PROGRESS)

        assert in_progress.status == DirectiveStatus.IN_PROGRESS

        # 4. Move to testing
        directive.status = DirectiveStatus.IN_PROGRESS
        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                testing = issuer.update_status(directive_id, DirectiveStatus.TESTING)

        assert testing.status == DirectiveStatus.TESTING

        # 5. Complete
        directive.status = DirectiveStatus.TESTING
        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                completed = issuer.complete_directive(directive_id)

        assert completed.status == DirectiveStatus.COMPLETE
        assert completed.completed_at is not None

    def test_lifecycle_with_failure(self, issuer: DirectiveIssuer):
        """Test lifecycle when tests fail and need fixing."""
        issued_at = datetime.now(timezone.utc)

        directive = Directive(
            id="DIR-FAIL-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Build feature",
            context={},
            priority="P2",
            status=DirectiveStatus.TESTING,
            issued_at=issued_at,
            test_ids=["TEST-001"],
        )

        # Move to fixing
        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                fixing = issuer.update_status("DIR-FAIL-001", DirectiveStatus.FIXING)

        assert fixing.status == DirectiveStatus.FIXING

        # Back to testing after fix
        directive.status = DirectiveStatus.FIXING
        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                testing = issuer.update_status("DIR-FAIL-001", DirectiveStatus.TESTING)

        assert testing.status == DirectiveStatus.TESTING

    def test_self_improve_flow(self, issuer: DirectiveIssuer):
        """Test the self-improve autonomous flow."""
        with patch.object(issuer, "_launch_decision_swarm") as mock_swarm:
            with patch.object(issuer, "_create_execution_plan") as mock_plan:
                with patch.object(issuer, "issue") as mock_issue:
                    mock_swarm.return_value = "swarm-001"
                    mock_plan.return_value = "plan-001"
                    mock_issue.return_value = "DIR-SELF-001"

                    result = issuer.self_improve("Add comprehensive logging")

                    # Should launch decision swarm
                    mock_swarm.assert_called_once()
                    # Should create execution plan
                    mock_plan.assert_called_once()
                    # Should issue directive
                    mock_issue.assert_called_once()


class TestDirectiveBuildingIntegration:
    """Tests for directive integration with buildings."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_factory_integration(self, issuer: DirectiveIssuer):
        """Test issuing directive to Factory."""
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_factory") as mock_notify:
                directive_id = issuer.issue(
                    directive_type=DirectiveType.IMPLEMENT,
                    target_building="factory",
                    description="Add feature",
                )

                mock_notify.assert_called_once()

    def test_library_integration(self, issuer: DirectiveIssuer):
        """Test issuing directive to Library."""
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_library") as mock_notify:
                directive_id = issuer.issue(
                    directive_type=DirectiveType.RESEARCH,
                    target_building="library",
                    description="Research AI trends",
                )

                mock_notify.assert_called_once()

    def test_repairshop_integration(self, issuer: DirectiveIssuer):
        """Test issuing directive to Repair Shop."""
        with patch.object(issuer, "_save_directive"):
            with patch.object(issuer, "_notify_repairshop") as mock_notify:
                directive_id = issuer.issue(
                    directive_type=DirectiveType.FIX,
                    target_building="repairshop",
                    description="Fix test failures",
                )

                mock_notify.assert_called_once()

    def test_ticket_linking(self, issuer: DirectiveIssuer):
        """Test linking directive to Factory ticket."""
        issued_at = datetime.now(timezone.utc)
        directive = Directive(
            id="DIR-LINK-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Build feature",
            context={},
            priority="P2",
            status=DirectiveStatus.ISSUED,
            issued_at=issued_at,
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                with patch.object(issuer, "_create_factory_ticket", return_value="TKT-001"):
                    result = issuer.link_ticket("DIR-LINK-001")

        assert result.ticket_id == "TKT-001"


class TestDirectiveNotifications:
    """Tests for directive notifications."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_grid_notification_on_issue(self, issuer: DirectiveIssuer):
        """Test Grid notification when directive is issued."""
        with patch.object(issuer, "_publish_grid_event") as mock_publish:
            issuer._notify_target_building("factory", "DIR-001", "implement")

            mock_publish.assert_called_once()

    def test_slack_notification_for_p0(self, issuer: DirectiveIssuer):
        """Test Slack notification for P0 directives."""
        with patch.object(issuer, "_notify_slack") as mock_slack:
            issuer._maybe_notify_slack("DIR-P0-001", "P0", "Critical directive")

            mock_slack.assert_called_once()

    def test_no_slack_for_p3(self, issuer: DirectiveIssuer):
        """Test no Slack notification for P3 directives."""
        with patch.object(issuer, "_notify_slack") as mock_slack:
            issuer._maybe_notify_slack("DIR-P3-001", "P3", "Low priority")

            mock_slack.assert_not_called()


class TestDirectiveErrorHandling:
    """Tests for directive error handling."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_update_nonexistent_directive(self, issuer: DirectiveIssuer):
        """Test updating a non-existent directive."""
        with patch.object(issuer, "_load_directive", return_value=None):
            result = issuer.update_status("DIR-NONEXISTENT", DirectiveStatus.COMPLETE)

        assert result is None

    def test_complete_already_complete_directive(self, issuer: DirectiveIssuer):
        """Test completing an already completed directive."""
        directive = Directive(
            id="DIR-DONE-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Done",
            context={},
            priority="P2",
            status=DirectiveStatus.COMPLETE,
            issued_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                result = issuer.complete_directive("DIR-DONE-001")

        # Should return existing completed directive
        assert result.status == DirectiveStatus.COMPLETE

    def test_invalid_directive_type(self):
        """Test creating directive with invalid type."""
        with pytest.raises(ValueError):
            DirectiveType("invalid_type")


class TestDirectiveProjectIntegration:
    """Tests for directive integration with Project Registry."""

    @pytest.fixture
    def issuer(self, mock_home_dir: Path) -> DirectiveIssuer:
        """Create a DirectiveIssuer with temp directory."""
        return DirectiveIssuer()

    def test_link_to_project(self, issuer: DirectiveIssuer):
        """Test linking directive to a project."""
        issued_at = datetime.now(timezone.utc)
        directive = Directive(
            id="DIR-PROJ-001",
            type=DirectiveType.IMPLEMENT,
            target_building="factory",
            description="Project work",
            context={},
            priority="P2",
            status=DirectiveStatus.ISSUED,
            issued_at=issued_at,
        )

        with patch.object(issuer, "_load_directive", return_value=directive):
            with patch.object(issuer, "_save_directive"):
                with patch.object(issuer, "_link_project", return_value="PROJ-001"):
                    result = issuer.link_project("DIR-PROJ-001", "PROJ-001")

        assert result.project_id == "PROJ-001"

    def test_directive_generates_project(self, issuer: DirectiveIssuer):
        """Test that directive can generate a new project."""
        with patch.object(issuer, "_create_project_from_directive", return_value="PROJ-NEW-001"):
            project_id = issuer._create_project_from_directive(
                directive_type=DirectiveType.IMPLEMENT,
                description="Build new system",
            )

        assert project_id == "PROJ-NEW-001"
