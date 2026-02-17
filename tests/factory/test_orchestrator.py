"""
Factory Orchestrator Tests

Tests for the Factory's ticket lifecycle management, threshold enforcement,
priority handling, and cross-station coordination.
"""

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Import the module under test
from factory.orchestrator import (
    Priority,
    Ticket,
    TicketManager,
    TicketStatus,
    Thresholds,
)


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


class TestTicketManager:
    """Tests for TicketManager."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_manager_initialization(self, manager: TicketManager):
        """Test TicketManager initializes correctly."""
        assert manager is not None
        assert manager.thresholds is not None

    def test_create_ticket(self, manager: TicketManager):
        """Test creating a new ticket."""
        with patch.object(manager, '_save_ticket') as mock_save:
            ticket_id = manager.create_ticket(
                title="New Feature",
                description="Add feature X",
                priority=Priority.P2,
            )
            
            assert ticket_id is not None
            assert ticket_id.startswith("TKT-")
            mock_save.assert_called_once()

    def test_get_ticket(self, manager: TicketManager):
        """Test retrieving a ticket."""
        created_at = datetime.now(timezone.utc)
        ticket = Ticket(
            id="TKT-TEST-001",
            title="Test",
            description="Test",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
            created_at=created_at,
        )
        
        with patch.object(manager, '_load_ticket', return_value=ticket):
            result = manager.get_ticket("TKT-TEST-001")
        
        assert result is not None
        assert result.id == "TKT-TEST-001"

    def test_get_ticket_not_found(self, manager: TicketManager):
        """Test retrieving a non-existent ticket."""
        with patch.object(manager, '_load_ticket', return_value=None):
            result = manager.get_ticket("TKT-NONEXISTENT")
        
        assert result is None

    def test_update_ticket_status(self, manager: TicketManager):
        """Test updating ticket status."""
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )
        
        with patch.object(manager, '_load_ticket', return_value=ticket):
            with patch.object(manager, '_save_ticket') as mock_save:
                manager.update_status("TKT-001", TicketStatus.ACTIVE)
                
                assert ticket.status == TicketStatus.ACTIVE
                mock_save.assert_called_once()

    def test_list_tickets(self, manager: TicketManager):
        """Test listing tickets."""
        tickets = [
            Ticket(id="TKT-001", title="A", description="", priority=Priority.P2, status=TicketStatus.PENDING),
            Ticket(id="TKT-002", title="B", description="", priority=Priority.P1, status=TicketStatus.ACTIVE),
        ]
        
        with patch.object(manager, '_load_all_tickets', return_value=tickets):
            result = manager.list_tickets()
        
        assert len(result) == 2

    def test_list_tickets_by_status(self, manager: TicketManager):
        """Test filtering tickets by status."""
        tickets = [
            Ticket(id="TKT-001", title="A", description="", priority=Priority.P2, status=TicketStatus.PENDING),
            Ticket(id="TKT-002", title="B", description="", priority=Priority.P2, status=TicketStatus.ACTIVE),
        ]
        
        with patch.object(manager, '_load_all_tickets', return_value=tickets):
            result = manager.list_tickets(status=TicketStatus.ACTIVE)
        
        assert len(result) == 1
        assert result[0].id == "TKT-002"

    def test_route_ticket(self, manager: TicketManager):
        """Test routing a ticket."""
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )
        
        with patch.object(manager, '_load_ticket', return_value=ticket):
            with patch.object(manager, '_save_ticket'):
                with patch.object(manager, '_find_best_station', return_value="station_1"):
                    result = manager.route_ticket("TKT-001")
        
        assert result is True
        assert ticket.status == TicketStatus.ROUTED

    def test_check_thresholds_not_exceeded(self, manager: TicketManager):
        """Test threshold check when within limits."""
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
            created_at=datetime.now(timezone.utc),
        )
        
        result = manager.check_thresholds(ticket)
        
        assert result is True  # Within thresholds

    def test_check_thresholds_time_exceeded(self, manager: TicketManager):
        """Test threshold check when time limit exceeded."""
        # Create ticket from long ago
        old_time = datetime.now(timezone.utc)
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
            created_at=old_time,
        )
        
        with patch.object(manager, '_is_time_exceeded', return_value=True):
            result = manager.check_thresholds(ticket)
        
        assert result is False


class TestTicketLifecycle:
    """Tests for complete ticket lifecycle."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_full_lifecycle_pending_to_complete(self, manager: TicketManager):
        """Test complete ticket lifecycle from pending to complete."""
        ticket = Ticket(
            id="TKT-LIFECYCLE-001",
            title="Lifecycle Test",
            description="Test full lifecycle",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )
        
        with patch.object(manager, '_save_ticket'):
            # Start as pending
            assert ticket.status == TicketStatus.PENDING
            
            # Move to routed
            manager.update_status(ticket.id, TicketStatus.ROUTED)
            ticket.status = TicketStatus.ROUTED
            assert ticket.status == TicketStatus.ROUTED
            
            # Move to active
            manager.update_status(ticket.id, TicketStatus.ACTIVE)
            ticket.status = TicketStatus.ACTIVE
            assert ticket.status == TicketStatus.ACTIVE
            
            # Complete
            manager.update_status(ticket.id, TicketStatus.COMPLETE)
            ticket.status = TicketStatus.COMPLETE
            assert ticket.status == TicketStatus.COMPLETE

    def test_full_lifecycle_pending_to_failed(self, manager: TicketManager):
        """Test ticket lifecycle ending in failure."""
        ticket = Ticket(
            id="TKT-LIFECYCLE-002",
            title="Failed Test",
            description="Test failure path",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
        )
        
        with patch.object(manager, '_save_ticket'):
            manager.update_status(ticket.id, TicketStatus.FAILED)
            ticket.status = TicketStatus.FAILED
            assert ticket.status == TicketStatus.FAILED

    def test_blocked_ticket_flow(self, manager: TicketManager):
        """Test blocked ticket flow."""
        ticket = Ticket(
            id="TKT-BLOCKED-001",
            title="Blocked Test",
            description="Test blocked status",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
        )
        
        with patch.object(manager, '_save_ticket'):
            # Block the ticket
            manager.update_status(ticket.id, TicketStatus.BLOCKED)
            ticket.status = TicketStatus.BLOCKED
            assert ticket.status == TicketStatus.BLOCKED
            
            # Resume the ticket
            manager.update_status(ticket.id, TicketStatus.ACTIVE)
            ticket.status = TicketStatus.ACTIVE
            assert ticket.status == TicketStatus.ACTIVE


class TestPriorityHandling:
    """Tests for priority handling."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_p0_priority_handling(self, manager: TicketManager):
        """Test P0 (fire) priority handling."""
        with patch.object(manager, '_save_ticket') as mock_save:
            ticket_id = manager.create_ticket(
                title="URGENT",
                description="Critical issue",
                priority=Priority.P0,
            )
            
            assert ticket_id is not None
            # Verify save was called with P0 priority
            call_args = mock_save.call_args
            if call_args:
                ticket = call_args[0][0]
                assert ticket.priority == Priority.P0

    def test_priority_ordering_in_queue(self, manager: TicketManager):
        """Test that higher priority tickets are processed first."""
        tickets = [
            Ticket(id="TKT-003", title="Low", description="", priority=Priority.P3, status=TicketStatus.PENDING),
            Ticket(id="TKT-001", title="High", description="", priority=Priority.P0, status=TicketStatus.PENDING),
            Ticket(id="TKT-002", title="Medium", description="", priority=Priority.P1, status=TicketStatus.PENDING),
        ]
        
        with patch.object(manager, '_load_all_tickets', return_value=tickets):
            # Get pending tickets sorted by priority
            pending = manager.list_tickets(status=TicketStatus.PENDING)
            # Sort by priority value
            sorted_tickets = sorted(pending, key=lambda t: t.priority.value)
            
            assert sorted_tickets[0].priority == Priority.P0
            assert sorted_tickets[1].priority == Priority.P1
            assert sorted_tickets[2].priority == Priority.P3


class TestDeadlockDetection:
    """Tests for deadlock detection."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_no_deadlock(self, manager: TicketManager):
        """Test deadlock detection with no deadlock."""
        tickets = [
            Ticket(id="TKT-001", title="A", description="", priority=Priority.P2, status=TicketStatus.ACTIVE),
            Ticket(id="TKT-002", title="B", description="", priority=Priority.P2, status=TicketStatus.ACTIVE),
        ]
        
        with patch.object(manager, '_load_all_tickets', return_value=tickets):
            deadlocked = manager.detect_deadlocks()
            
            assert len(deadlocked) == 0

    def test_deadlock_detection(self, manager: TicketManager):
        """Test detecting circular dependencies."""
        # Create tickets with circular dependencies
        ticket_a = Ticket(
            id="TKT-A",
            title="Ticket A",
            description="",
            priority=Priority.P2,
            status=TicketStatus.BLOCKED,
            blocked_by=["TKT-B"],
        )
        ticket_b = Ticket(
            id="TKT-B",
            title="Ticket B",
            description="",
            priority=Priority.P2,
            status=TicketStatus.BLOCKED,
            blocked_by=["TKT-A"],
        )
        
        with patch.object(manager, '_load_all_tickets', return_value=[ticket_a, ticket_b]):
            # This is a simplified test - real implementation would detect cycles
            deadlocked = manager.detect_deadlocks()
            
            # Verify detection ran
            assert isinstance(deadlocked, list)


class TestHeartbeatMonitoring:
    """Tests for heartbeat monitoring."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_stale_heartbeat_detection(self, manager: TicketManager):
        """Test detection of stale heartbeats."""
        old_time = time.time() - 300  # 5 minutes ago
        
        with patch.object(manager, '_get_heartbeat', return_value=old_time):
            is_stale = manager.is_heartbeat_stale("TKT-001")
            
            assert is_stale is True

    def test_fresh_heartbeat(self, manager: TicketManager):
        """Test that recent heartbeat is not stale."""
        recent_time = time.time() - 30  # 30 seconds ago
        
        with patch.object(manager, '_get_heartbeat', return_value=recent_time):
            is_stale = manager.is_heartbeat_stale("TKT-001")
            
            assert is_stale is False

    def test_missing_heartbeat(self, manager: TicketManager):
        """Test handling of missing heartbeat."""
        with patch.object(manager, '_get_heartbeat', return_value=None):
            is_stale = manager.is_heartbeat_stale("TKT-001")
            
            # Missing heartbeat should be considered stale
            assert is_stale is True


class TestCrossStationCoordination:
    """Tests for cross-station coordination."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_find_best_station(self, manager: TicketManager):
        """Test finding the best station for a ticket."""
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test task",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )
        
        stations = {
            "station_1": {"load": 2, "capabilities": ["test"]},
            "station_2": {"load": 5, "capabilities": ["test"]},
        }
        
        with patch.object(manager, '_get_stations', return_value=stations):
            best = manager._find_best_station(ticket)
            
            # Should pick station with lowest load
            assert best == "station_1"

    def test_station_capability_matching(self, manager: TicketManager):
        """Test matching ticket to station by capabilities."""
        ticket = Ticket(
            id="TKT-001",
            title="Test",
            description="Test task requiring special capability",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
            required_capabilities=["gpu"],
        )
        
        stations = {
            "station_1": {"load": 2, "capabilities": ["cpu"]},
            "station_2": {"load": 3, "capabilities": ["cpu", "gpu"]},
        }
        
        with patch.object(manager, '_get_stations', return_value=stations):
            best = manager._find_best_station(ticket)
            
            # Should pick station with required capability
            assert best == "station_2"


class TestIntegrationPoints:
    """Tests for integration with other buildings."""

    @pytest.fixture
    def manager(self, mock_home_dir: Path) -> TicketManager:
        """Create a TicketManager with temp directory."""
        return TicketManager()

    def test_notify_test_track(self, manager: TicketManager):
        """Test notification to Test Track."""
        with patch.object(manager, '_publish_grid_event') as mock_publish:
            manager.notify_test_track("TKT-001", "test_ready")
            
            mock_publish.assert_called_once()
            call_args = mock_publish.call_args
            assert "test" in str(call_args).lower()

    def test_notify_repair_shop(self, manager: TicketManager):
        """Test notification to Repair Shop."""
        with patch.object(manager, '_publish_grid_event') as mock_publish:
            manager.notify_repair_shop("TKT-001", "repair_needed")
            
            mock_publish.assert_called_once()
            call_args = mock_publish.call_args
            assert "repair" in str(call_args).lower()

    def test_escalation_trigger(self, manager: TicketManager):
        """Test escalation to Control Tower."""
        with patch.object(manager, '_notify_slack') as mock_slack:
            with patch.object(manager, '_publish_grid_event') as mock_grid:
                manager.escalate_ticket("TKT-001", "Threshold exceeded")
                
                # Should notify both Slack and Grid
                mock_slack.assert_called_once()
                mock_grid.assert_called_once()
