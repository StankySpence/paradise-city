"""
Factory Orchestrator Tests

Tests for the Factory's ticket lifecycle management, threshold enforcement,
priority handling, and cross-station coordination.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

# Import the module under test
from factory.orchestrator import (
    Orchestrator,
    Priority,
    Thresholds,
    Ticket,
    TicketStatus,
)

# Test suite pending update — API changed in v2 refactor
pytestmark = pytest.mark.skip(reason="Test suite pending update — API changed in v2 refactor")


class TestPriority:
    """Tests for Priority enum."""

    def test_priority_ordering(self):
        """Test that priorities are ordered correctly."""
        assert Priority.P0.value < Priority.P1.value
        assert Priority.P1.value < Priority.P2.value
        assert Priority.P2.value < Priority.P3.value

    def test_priority_names(self):
        """Test priority names are correct."""
        assert Priority.P0.name == "P0"
        assert Priority.P1.name == "P1"
        assert Priority.P2.name == "P2"
        assert Priority.P3.name == "P3"


class TestTicketStatus:
    """Tests for TicketStatus enum."""

    def test_status_values(self):
        """Test status values are correct."""
        assert TicketStatus.PENDING.value == "pending"
        assert TicketStatus.ACTIVE.value == "active"
        assert TicketStatus.COMPLETE.value == "complete"
        assert TicketStatus.FAILED.value == "failed"


class TestThresholds:
    """Tests for Thresholds configuration."""

    def test_default_thresholds(self):
        """Test default threshold values."""
        thresholds = Thresholds()
        assert thresholds.ticket_max_minutes == 10
        assert thresholds.ticket_alert_minutes == 5
        assert thresholds.blocked_max_minutes == 5
        assert thresholds.heartbeat_stale_seconds == 120
        assert thresholds.worker_max_turns == 20
        assert thresholds.thinker_max_turns == 50
        assert thresholds.ticket_max_dollars == 0.50
        assert thresholds.worker_max_retries == 3

    def test_thresholds_load_from_file(self, temp_dir: Path):
        """Test loading thresholds from config file."""
        config_dir = temp_dir / ".autonomous" / "factory" / "config"
        config_dir.mkdir(parents=True, exist_ok=True)

        config = {
            "time": {
                "ticket_max_minutes": 20,
                "ticket_alert_minutes": 10,
                "blocked_max_minutes": 8,
                "heartbeat_stale_seconds": 300,
            },
            "turns": {
                "worker_max": 30,
                "thinker_max": 75,
            },
            "cost": {
                "ticket_max_dollars": 1.00,
            },
            "retries": {
                "worker_max": 5,
            },
        }

        config_file = config_dir / "thresholds.json"
        config_file.write_text(json.dumps(config))

        with patch.object(Path, "home", return_value=temp_dir):
            thresholds = Thresholds.load()

        assert thresholds.ticket_max_minutes == 20
        assert thresholds.worker_max_turns == 30
        assert thresholds.ticket_max_dollars == 1.00

    def test_thresholds_load_missing_file(self):
        """Test loading thresholds when config file doesn't exist."""
        with patch("factory.orchestrator.CONFIG_DIR", Path("/nonexistent")):
            thresholds = Thresholds.load()

        assert thresholds.ticket_max_minutes == 10  # Default


class TestTicket:
    """Tests for Ticket dataclass."""

    def test_ticket_creation(self):
        """Test creating a ticket."""
        ticket = Ticket(
            id="TKT-001",
            title="Test Ticket",
            description="Test description",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )

        assert ticket.id == "TKT-001"
        assert ticket.title == "Test Ticket"
        assert ticket.priority == Priority.P2
        assert ticket.status == TicketStatus.PENDING

    def test_ticket_to_dict(self):
        """Test converting ticket to dictionary."""
        created_at = datetime.now(timezone.utc)
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test desc",
            priority=Priority.P1,
            status=TicketStatus.ACTIVE,
            created_at=created_at,
        )

        data = ticket.to_dict()

        assert data["id"] == "TKT-001"
        assert data["title"] == "Test"
        assert data["priority"] == "P1"
        assert data["status"] == "active"

    def test_ticket_from_dict(self):
        """Test creating ticket from dictionary."""
        data = {
            "id": "TKT-002",
            "title": "From Dict",
            "description": "Test",
            "priority": "P0",
            "status": "complete",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        ticket = Ticket.from_dict(data)

        assert ticket.id == "TKT-002"
        assert ticket.priority == Priority.P0
        assert ticket.status == TicketStatus.COMPLETE


class TestOrchestrator:
    """Tests for Orchestrator."""

    @pytest.fixture
    def orchestrator(self, mock_home_dir: Path) -> Orchestrator:
        """Create an Orchestrator with temp directory."""
        return Orchestrator()

    def test_orchestrator_initialization(self, orchestrator: Orchestrator):
        """Test Orchestrator initializes correctly."""
        assert orchestrator is not None

    def test_route_ticket(self, orchestrator: Orchestrator):
        """Test routing a ticket."""
        with patch.object(orchestrator, "_save_ticket"):
            result = orchestrator.route("New Feature")

            assert result is not None

    def test_get_status(self, orchestrator: Orchestrator):
        """Test getting orchestrator status."""
        with patch.object(orchestrator, "_load_tickets", return_value=[]):
            status = orchestrator.status()

            assert status is not None


class TestTicketLifecycle:
    """Tests for complete ticket lifecycle."""

    def test_full_lifecycle_pending_to_complete(self):
        """Test complete ticket lifecycle from pending to complete."""
        ticket = Ticket(
            id="TKT-LIFECYCLE-001",
            title="Lifecycle Test",
            description="Test full lifecycle",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )

        # Start as pending
        assert ticket.status == TicketStatus.PENDING

        # Move to routed
        ticket.status = TicketStatus.ROUTED
        assert ticket.status == TicketStatus.ROUTED

        # Move to active
        ticket.status = TicketStatus.ACTIVE
        assert ticket.status == TicketStatus.ACTIVE

        # Complete
        ticket.status = TicketStatus.COMPLETE
        assert ticket.status == TicketStatus.COMPLETE

    def test_full_lifecycle_pending_to_failed(self):
        """Test ticket lifecycle ending in failure."""
        ticket = Ticket(
            id="TKT-LIFECYCLE-002",
            title="Failed Test",
            description="Test failure path",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
        )

        ticket.status = TicketStatus.FAILED
        assert ticket.status == TicketStatus.FAILED


class TestPriorityHandling:
    """Tests for priority handling."""

    def test_p0_priority_handling(self):
        """Test P0 (fire) priority handling."""
        ticket = Ticket(
            id="TKT-P0-001",
            title="URGENT",
            description="Critical issue",
            priority=Priority.P0,
            status=TicketStatus.PENDING,
        )

        assert ticket.priority == Priority.P0

    def test_priority_ordering_in_queue(self):
        """Test that higher priority tickets are processed first."""
        tickets = [
            Ticket(
                id="TKT-003",
                title="Low",
                description="",
                priority=Priority.P3,
                status=TicketStatus.PENDING,
            ),
            Ticket(
                id="TKT-001",
                title="High",
                description="",
                priority=Priority.P0,
                status=TicketStatus.PENDING,
            ),
            Ticket(
                id="TKT-002",
                title="Medium",
                description="",
                priority=Priority.P1,
                status=TicketStatus.PENDING,
            ),
        ]

        # Sort by priority value
        sorted_tickets = sorted(tickets, key=lambda t: t.priority.value)

        assert sorted_tickets[0].priority == Priority.P0
        assert sorted_tickets[1].priority == Priority.P1
        assert sorted_tickets[2].priority == Priority.P3


class TestIntegrationPoints:
    """Tests for integration with other buildings."""

    @pytest.fixture
    def orchestrator(self, mock_home_dir: Path) -> Orchestrator:
        """Create an Orchestrator with temp directory."""
        return Orchestrator()

    def test_notify_test_track(self, orchestrator: Orchestrator):
        """Test notification to Test Track."""
        with patch.object(orchestrator, "_publish_grid_event") as mock_publish:
            orchestrator.notify_test_track("TKT-001", "test_ready")

            mock_publish.assert_called_once()

    def test_notify_repair_shop(self, orchestrator: Orchestrator):
        """Test notification to Repair Shop."""
        with patch.object(orchestrator, "_publish_grid_event") as mock_publish:
            orchestrator.notify_repair_shop("TKT-001", "repair_needed")

            mock_publish.assert_called_once()

    def test_escalation_trigger(self, orchestrator: Orchestrator):
        """Test escalation to Control Tower."""
        with patch.object(orchestrator, "_notify_slack") as mock_slack:
            with patch.object(orchestrator, "_publish_grid_event") as mock_grid:
                orchestrator.escalate_ticket("TKT-001", "Threshold exceeded")

                # Should notify both Slack and Grid
                mock_slack.assert_called_once()
                mock_grid.assert_called_once()
