"""
Unit tests for Factory Orchestrator.

Tests the Orchestrator, Ticket, Thresholds, and FileLock classes
that manage ticket lifecycle and threshold enforcement.
"""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from factory.orchestrator import (
    FileLock,
    Orchestrator,
    Priority,
    Thresholds,
    Ticket,
    TicketStatus,
)


# =============================================================================
# Shared Fixtures
# =============================================================================


@pytest.fixture
def orch_dirs(tmp_path):
    """Patch all factory.orchestrator directory constants to use tmp_path."""
    patches = [
        patch("factory.orchestrator.FACTORY_ROOT", tmp_path),
        patch("factory.orchestrator.CONFIG_DIR", tmp_path / "config"),
        patch("factory.orchestrator.TICKETS_DIR", tmp_path / "tickets"),
        patch("factory.orchestrator.PASSES_DIR", tmp_path / "passes"),
        patch("factory.orchestrator.PLATES_DIR", tmp_path / "plates"),
        patch("factory.orchestrator.HEALTH_DIR", tmp_path / "health"),
        patch("factory.orchestrator.LOCKS_DB", tmp_path / "locks.db"),
    ]
    for p in patches:
        p.start()
    yield tmp_path
    for p in patches:
        p.stop()


@pytest.fixture
def mock_externals():
    """Mock all external lazy imports for orchestrator."""
    with patch("factory.orchestrator.get_governor", return_value=None), \
         patch("factory.orchestrator.get_work_registry", return_value=None), \
         patch("factory.orchestrator.get_feedback", return_value=None), \
         patch("factory.orchestrator.get_memory_integration", return_value=None), \
         patch("factory.orchestrator.get_memory_v2", return_value=None), \
         patch("factory.orchestrator._notify_slack"), \
         patch("factory.orchestrator.get_escalation_engine", return_value=None):
        yield


@pytest.fixture
def orch(orch_dirs, mock_externals):
    """Create an Orchestrator with all paths and externals mocked."""
    o = Orchestrator()
    # Mock postal-dependent methods to avoid import issues
    o._report_to_tower = MagicMock()
    o._send_to_testtrack = MagicMock()
    return o


# =============================================================================
# Ticket Dataclass Tests
# =============================================================================


class TestTicketDataclass:
    """Tests for the Ticket dataclass."""

    def test_ticket_creation_with_defaults(self):
        """Ticket should be created with default values."""
        ticket = Ticket(id="TKT-001", description="Test task")

        assert ticket.id == "TKT-001"
        assert ticket.description == "Test task"
        assert ticket.priority == Priority.P2
        assert ticket.status == TicketStatus.PENDING
        assert ticket.station is None
        assert ticket.turns == 0
        assert ticket.cost == 0.0
        assert ticket.retries == 0
        assert ticket.dependencies == []
        assert ticket.metadata == {}

    def test_ticket_creation_with_all_fields(self):
        """Ticket should accept all optional fields."""
        now = datetime.now()
        ticket = Ticket(
            id="TKT-002",
            description="Complex task",
            priority=Priority.P1,
            status=TicketStatus.ACTIVE,
            station="builder",
            created_at=now,
            started_at=now,
            turns=5,
            cost=0.25,
            retries=1,
            dependencies=["TKT-001"],
            parent_ticket="TKT-000",
            metadata={"key": "value"},
        )

        assert ticket.priority == Priority.P1
        assert ticket.status == TicketStatus.ACTIVE
        assert ticket.station == "builder"
        assert ticket.turns == 5
        assert ticket.cost == 0.25
        assert ticket.retries == 1
        assert ticket.dependencies == ["TKT-001"]
        assert ticket.parent_ticket == "TKT-000"
        assert ticket.metadata == {"key": "value"}

    def test_ticket_to_dict(self):
        """Ticket.to_dict() should return serializable dict."""
        now = datetime.now()
        ticket = Ticket(
            id="TKT-003",
            description="Test",
            priority=Priority.P0,
            status=TicketStatus.ROUTED,
            station="verifier",
            created_at=now,
            started_at=now,
            turns=3,
            cost=0.15,
        )

        result = ticket.to_dict()

        assert isinstance(result, dict)
        assert result["id"] == "TKT-003"
        assert result["description"] == "Test"
        assert result["priority"] == "P0"
        assert result["status"] == "routed"
        assert result["station"] == "verifier"
        assert result["turns"] == 3
        assert result["cost"] == 0.15
        assert isinstance(result["created_at"], str)

    def test_ticket_to_dict_with_metadata(self):
        """Ticket.to_dict() should include metadata when present."""
        ticket = Ticket(
            id="TKT-004",
            description="Test",
            metadata={"agent_id": "agent-1", "worker_id": "worker-1"},
        )

        result = ticket.to_dict()

        assert "metadata" in result
        assert result["metadata"]["agent_id"] == "agent-1"

    def test_ticket_to_dict_without_metadata(self):
        """Ticket.to_dict() should omit metadata when empty."""
        ticket = Ticket(id="TKT-004b", description="Test")

        result = ticket.to_dict()

        assert "metadata" not in result

    def test_ticket_from_dict(self):
        """Ticket.from_dict() should restore ticket from dict."""
        now = datetime.now()
        data = {
            "id": "TKT-005",
            "description": "Restore test",
            "priority": "P1",
            "status": "active",
            "station": "builder",
            "created_at": now.isoformat(),
            "started_at": now.isoformat(),
            "turns": 7,
            "cost": 0.30,
            "retries": 2,
            "dependencies": ["TKT-004"],
            "parent_ticket": "TKT-003",
        }

        ticket = Ticket.from_dict(data)

        assert ticket.id == "TKT-005"
        assert ticket.description == "Restore test"
        assert ticket.priority == Priority.P1
        assert ticket.status == TicketStatus.ACTIVE
        assert ticket.station == "builder"
        assert ticket.turns == 7
        assert ticket.cost == 0.30
        assert ticket.retries == 2
        assert ticket.dependencies == ["TKT-004"]
        assert ticket.parent_ticket == "TKT-003"

    def test_ticket_from_dict_with_metadata(self):
        """Ticket.from_dict() should restore metadata."""
        data = {
            "id": "TKT-006",
            "description": "Test",
            "metadata": {"key": "value", "num": 42},
        }

        ticket = Ticket.from_dict(data)

        assert ticket.metadata == {"key": "value", "num": 42}

    def test_ticket_from_dict_minimal(self):
        """Ticket.from_dict() should handle minimal data."""
        data = {
            "id": "TKT-MIN",
            "description": "Minimal",
        }

        ticket = Ticket.from_dict(data)

        assert ticket.id == "TKT-MIN"
        assert ticket.priority == Priority.P2  # Default
        assert ticket.status == TicketStatus.PENDING  # Default
        assert ticket.turns == 0
        assert ticket.cost == 0.0

    def test_ticket_to_dict_from_dict_roundtrip(self):
        """Ticket roundtrip should preserve all data."""
        now = datetime.now()
        original = Ticket(
            id="TKT-007",
            description="Roundtrip test",
            priority=Priority.P0,
            status=TicketStatus.BLOCKED,
            station="researcher",
            created_at=now,
            blocked_at=now,
            turns=10,
            cost=0.50,
            retries=3,
            dependencies=["TKT-005", "TKT-006"],
            metadata={"test": "data"},
        )

        data = original.to_dict()
        restored = Ticket.from_dict(data)

        assert restored.id == original.id
        assert restored.description == original.description
        assert restored.priority == original.priority
        assert restored.status == original.status
        assert restored.station == original.station
        assert restored.turns == original.turns
        assert restored.cost == original.cost
        assert restored.retries == original.retries
        assert restored.dependencies == original.dependencies
        assert restored.metadata == original.metadata

    def test_ticket_to_dict_json_serializable(self):
        """Ticket.to_dict() output should be JSON serializable."""
        now = datetime.now()
        ticket = Ticket(
            id="TKT-JSON",
            description="JSON test",
            priority=Priority.P1,
            started_at=now,
            completed_at=now,
            metadata={"nested": {"key": "val"}},
        )

        data = ticket.to_dict()
        json_str = json.dumps(data)
        parsed = json.loads(json_str)

        assert parsed["id"] == "TKT-JSON"

    def test_ticket_status_enum_values(self):
        """TicketStatus enum should have expected values."""
        assert TicketStatus.PENDING.value == "pending"
        assert TicketStatus.ROUTED.value == "routed"
        assert TicketStatus.ACTIVE.value == "active"
        assert TicketStatus.BLOCKED.value == "blocked"
        assert TicketStatus.SUSPENDED.value == "suspended"
        assert TicketStatus.COMPLETE.value == "complete"
        assert TicketStatus.FAILED.value == "failed"
        assert TicketStatus.ABORTED.value == "aborted"

    def test_priority_enum_values(self):
        """Priority enum should have expected values."""
        assert Priority.P0.value == 0
        assert Priority.P1.value == 1
        assert Priority.P2.value == 2
        assert Priority.P3.value == 3

    def test_ticket_save_pending(self, orch_dirs):
        """Ticket.save() should save pending tickets to pending dir."""
        ticket = Ticket(
            id="TKT-SAVE",
            description="Save test",
            status=TicketStatus.PENDING,
        )
        path = ticket.save()

        assert path.exists()
        assert "pending" in str(path)
        data = json.loads(path.read_text())
        assert data["id"] == "TKT-SAVE"

    def test_ticket_save_complete(self, orch_dirs):
        """Ticket.save() should save completed tickets to success plates."""
        ticket = Ticket(
            id="TKT-COMP",
            description="Done",
            status=TicketStatus.COMPLETE,
        )
        path = ticket.save()

        assert path.exists()
        assert "success" in str(path)

    def test_ticket_from_file(self, orch_dirs):
        """Ticket.from_file() should load from a JSON file."""
        ticket = Ticket(id="TKT-FILE", description="File test")
        saved_path = ticket.save()

        loaded = Ticket.from_file(saved_path)

        assert loaded.id == "TKT-FILE"
        assert loaded.description == "File test"


# =============================================================================
# Thresholds Tests
# =============================================================================


class TestThresholds:
    """Tests for the Thresholds dataclass."""

    def test_thresholds_defaults(self):
        """Thresholds should have default values."""
        thresholds = Thresholds()

        assert thresholds.ticket_max_minutes == 10
        assert thresholds.ticket_alert_minutes == 5
        assert thresholds.blocked_max_minutes == 5
        assert thresholds.heartbeat_stale_seconds == 120
        assert thresholds.worker_max_turns == 20
        assert thresholds.thinker_max_turns == 50
        assert thresholds.ticket_max_dollars == 0.50
        assert thresholds.worker_max_retries == 3

    def test_thresholds_load_from_file(self, tmp_path):
        """Thresholds.load() should read from config file."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()

        config_data = {
            "time": {
                "ticket_max_minutes": 15,
                "ticket_alert_minutes": 8,
                "blocked_max_minutes": 10,
                "heartbeat_stale_seconds": 180,
            },
            "turns": {
                "worker_max": 30,
                "thinker_max": 60,
            },
            "cost": {
                "ticket_max_dollars": 1.00,
            },
            "retries": {
                "worker_max": 5,
            },
        }

        config_file = config_dir / "thresholds.json"
        config_file.write_text(json.dumps(config_data))

        with patch("factory.orchestrator.CONFIG_DIR", config_dir):
            thresholds = Thresholds.load()

        assert thresholds.ticket_max_minutes == 15
        assert thresholds.ticket_alert_minutes == 8
        assert thresholds.blocked_max_minutes == 10
        assert thresholds.heartbeat_stale_seconds == 180
        assert thresholds.worker_max_turns == 30
        assert thresholds.thinker_max_turns == 60
        assert thresholds.ticket_max_dollars == 1.00
        assert thresholds.worker_max_retries == 5

    def test_thresholds_load_missing_file(self, tmp_path):
        """Thresholds.load() should return defaults if file missing."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()

        with patch("factory.orchestrator.CONFIG_DIR", config_dir):
            thresholds = Thresholds.load()

        assert thresholds.ticket_max_minutes == 10
        assert thresholds.worker_max_turns == 20

    def test_thresholds_load_partial_config(self, tmp_path):
        """Thresholds.load() should use defaults for missing fields."""
        config_dir = tmp_path / "config"
        config_dir.mkdir()

        config_data = {
            "time": {
                "ticket_max_minutes": 20,
            },
        }

        config_file = config_dir / "thresholds.json"
        config_file.write_text(json.dumps(config_data))

        with patch("factory.orchestrator.CONFIG_DIR", config_dir):
            thresholds = Thresholds.load()

        assert thresholds.ticket_max_minutes == 20
        assert thresholds.worker_max_turns == 20  # Default

    def test_thresholds_custom_values(self):
        """Thresholds should accept custom values."""
        t = Thresholds(
            ticket_max_minutes=30,
            ticket_max_dollars=2.0,
            worker_max_retries=10,
        )
        assert t.ticket_max_minutes == 30
        assert t.ticket_max_dollars == 2.0
        assert t.worker_max_retries == 10


# =============================================================================
# FileLock Tests
# =============================================================================


class TestFileLock:
    """Tests for the FileLock class."""

    def test_filelock_acquire(self, tmp_path):
        """FileLock.acquire() should acquire lock."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        result = lock.acquire("/path/to/file", "worker-1")

        assert result is True

    def test_filelock_acquire_same_holder(self, tmp_path):
        """FileLock.acquire() should fail if already locked."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file", "worker-1")
        result = lock.acquire("/path/to/file", "worker-2")

        assert result is False

    def test_filelock_release(self, tmp_path):
        """FileLock.release() should release lock."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file", "worker-1")
        result = lock.release("/path/to/file", "worker-1")

        assert result is True

    def test_filelock_release_wrong_holder(self, tmp_path):
        """FileLock.release() should fail if not lock holder."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file", "worker-1")
        result = lock.release("/path/to/file", "worker-2")

        assert result is False

    def test_filelock_is_locked(self, tmp_path):
        """FileLock.is_locked() should return holder."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file", "worker-1")
        holder = lock.is_locked("/path/to/file")

        assert holder == "worker-1"

    def test_filelock_is_locked_not_locked(self, tmp_path):
        """FileLock.is_locked() should return None if not locked."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        holder = lock.is_locked("/path/to/file")

        assert holder is None

    def test_filelock_ttl_expiry(self, tmp_path):
        """FileLock should expire after TTL."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        # Acquire with 1 second TTL
        lock.acquire("/path/to/file", "worker-1", ttl_seconds=1)

        # Manually expire the lock by updating expires_at
        with sqlite3.connect(db_path) as conn:
            past_time = (datetime.now() - timedelta(seconds=10)).isoformat()
            conn.execute(
                "UPDATE locks SET expires_at = ? WHERE path = ?",
                (past_time, "/path/to/file")
            )

        # Should be able to acquire again
        result = lock.acquire("/path/to/file", "worker-2")
        assert result is True

    def test_filelock_multiple_paths(self, tmp_path):
        """FileLock should handle multiple paths independently."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file1", "worker-1")
        lock.acquire("/path/to/file2", "worker-2")

        assert lock.is_locked("/path/to/file1") == "worker-1"
        assert lock.is_locked("/path/to/file2") == "worker-2"

    def test_filelock_release_then_reacquire(self, tmp_path):
        """FileLock should allow reacquire after release."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        lock.acquire("/path/to/file", "worker-1")
        lock.release("/path/to/file", "worker-1")

        result = lock.acquire("/path/to/file", "worker-2")
        assert result is True
        assert lock.is_locked("/path/to/file") == "worker-2"

    def test_filelock_release_unlocked_path(self, tmp_path):
        """FileLock.release() on unlocked path should return False."""
        db_path = tmp_path / "locks.db"
        lock = FileLock(db_path)

        result = lock.release("/not/locked", "worker-1")
        assert result is False


# =============================================================================
# Orchestrator Basic Tests
# =============================================================================


class TestOrchestratorBasic:
    """Basic tests for the Orchestrator class."""

    def test_orchestrator_creation(self, orch):
        """Orchestrator should initialize with thresholds."""
        assert orch is not None
        assert isinstance(orch.thresholds, Thresholds)

    def test_orchestrator_ensures_directories(self, orch_dirs, mock_externals):
        """Orchestrator should create necessary directories."""
        Orchestrator()

        assert (orch_dirs / "tickets" / "pending").exists()
        assert (orch_dirs / "tickets" / "active").exists()
        assert (orch_dirs / "tickets" / "blocked").exists()
        assert (orch_dirs / "plates" / "success").exists()
        assert (orch_dirs / "plates" / "failed").exists()

    def test_orchestrator_loads_stations_config(self, orch):
        """Orchestrator should load stations config."""
        assert hasattr(orch, "stations_config")
        assert isinstance(orch.stations_config, dict)

    def test_orchestrator_loads_priorities_config(self, orch):
        """Orchestrator should load priorities config."""
        assert hasattr(orch, "priorities_config")
        assert isinstance(orch.priorities_config, dict)


# =============================================================================
# Orchestrator Ticket Creation Tests
# =============================================================================


class TestOrchestratorTicketCreation:
    """Tests for Orchestrator ticket creation."""

    def test_create_ticket_with_priority(self, orch):
        """create_ticket() should create ticket with specified priority."""
        ticket = orch.create_ticket("Test task", priority="P1")

        assert ticket.description == "Test task"
        assert ticket.priority == Priority.P1
        assert ticket.status == TicketStatus.PENDING
        assert ticket.id.startswith("TKT-")

    def test_create_ticket_default_priority(self, orch):
        """create_ticket() should use P2 as default priority."""
        ticket = orch.create_ticket("Test task")

        assert ticket.priority == Priority.P2

    def test_create_ticket_saves_file(self, orch, orch_dirs):
        """create_ticket() should save ticket to pending directory."""
        ticket = orch.create_ticket("Test task")

        ticket_file = orch_dirs / "tickets" / "pending" / f"{ticket.id}.json"
        assert ticket_file.exists()

    def test_create_ticket_sequential_ids(self, orch):
        """create_ticket() should generate sequential IDs."""
        ticket1 = orch.create_ticket("Task 1")
        ticket2 = orch.create_ticket("Task 2")

        id1_num = int(ticket1.id.split("-")[1])
        id2_num = int(ticket2.id.split("-")[1])
        assert id2_num == id1_num + 1

    def test_create_ticket_with_governor_approval(self, orch_dirs):
        """create_ticket() should check governor for budget approval."""
        mock_gov = MagicMock()
        mock_gov.request_spawn.return_value = (True, "approved")

        with patch("factory.orchestrator.get_governor", return_value=mock_gov), \
             patch("factory.orchestrator.get_work_registry", return_value=None), \
             patch("factory.orchestrator.get_feedback", return_value=None), \
             patch("factory.orchestrator.get_memory_integration", return_value=None), \
             patch("factory.orchestrator.get_memory_v2", return_value=None), \
             patch("factory.orchestrator._notify_slack"), \
             patch("factory.orchestrator.get_escalation_engine", return_value=None):
            o = Orchestrator()
            o.create_ticket("Test")

        mock_gov.request_spawn.assert_called_once()

    def test_extract_topics(self, orch):
        """_extract_topics() should find keywords in description."""
        topics = orch._extract_topics("implement auth login endpoint")
        assert "auth" in topics
        assert "login" in topics

    def test_extract_topics_empty(self, orch):
        """_extract_topics() should return empty for no keywords."""
        topics = orch._extract_topics("something unrelated")
        assert topics == []


# =============================================================================
# Orchestrator Routing Tests
# =============================================================================


class TestOrchestratorRouting:
    """Tests for Orchestrator ticket routing."""

    def test_route_ticket_to_verifier(self, orch):
        """route_ticket() should route test tasks to verifier."""
        ticket = orch.create_ticket("Run tests", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "verifier"
        assert ticket.station == "verifier"
        assert ticket.status == TicketStatus.ROUTED

    def test_route_ticket_to_researcher(self, orch):
        """route_ticket() should route research tasks to researcher."""
        ticket = orch.create_ticket("Research API patterns", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "researcher"

    def test_route_ticket_to_coordinator(self, orch):
        """route_ticket() should route planning tasks to coordinator."""
        ticket = orch.create_ticket("Plan architecture", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "coordinator"

    def test_route_ticket_to_prep_worker(self, orch):
        """route_ticket() should route setup tasks to prep_worker."""
        ticket = orch.create_ticket("Setup development environment", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "prep_worker"

    def test_route_ticket_to_dispatcher(self, orch):
        """route_ticket() should route review tasks to dispatcher."""
        ticket = orch.create_ticket("Review pull request", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "dispatcher"

    def test_route_ticket_default_to_builder(self, orch):
        """route_ticket() should default to builder."""
        ticket = orch.create_ticket("Implement feature", priority="P2")
        station = orch.route_ticket(ticket)

        assert station == "builder"

    def test_route_ticket_moves_file(self, orch, orch_dirs):
        """route_ticket() should move ticket from pending to active."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)

        pending_file = orch_dirs / "tickets" / "pending" / f"{ticket.id}.json"
        active_file = orch_dirs / "tickets" / "active" / f"{ticket.id}.json"

        assert not pending_file.exists()
        assert active_file.exists()


# =============================================================================
# Orchestrator Threshold Tests
# =============================================================================


class TestOrchestratorThresholds:
    """Tests for Orchestrator threshold checking."""

    def test_check_thresholds_time_exceeded(self, orch):
        """check_thresholds() should detect time violations."""
        orch.thresholds.ticket_max_minutes = 10

        past_time = datetime.now() - timedelta(minutes=15)
        ticket = Ticket(id="TKT-001", description="Test", started_at=past_time)

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("TIME_EXCEEDED" in v for v in violations)

    def test_check_thresholds_time_warning(self, orch):
        """check_thresholds() should detect time warnings."""
        orch.thresholds.ticket_alert_minutes = 5
        orch.thresholds.ticket_max_minutes = 10

        past_time = datetime.now() - timedelta(minutes=7)
        ticket = Ticket(id="TKT-002", description="Test", started_at=past_time)

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("TIME_WARNING" in v for v in violations)

    def test_check_thresholds_blocked_too_long(self, orch):
        """check_thresholds() should detect blocked violations."""
        orch.thresholds.blocked_max_minutes = 5

        past_time = datetime.now() - timedelta(minutes=10)
        ticket = Ticket(
            id="TKT-003",
            description="Test",
            status=TicketStatus.BLOCKED,
            blocked_at=past_time,
        )

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("BLOCKED_TOO_LONG" in v for v in violations)

    def test_check_thresholds_turns_exceeded(self, orch):
        """check_thresholds() should detect turns violations."""
        orch.thresholds.worker_max_turns = 20

        ticket = Ticket(id="TKT-004", description="Test", turns=25)

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("TURNS_EXCEEDED" in v for v in violations)

    def test_check_thresholds_cost_exceeded(self, orch):
        """check_thresholds() should detect cost violations."""
        orch.thresholds.ticket_max_dollars = 0.50

        ticket = Ticket(id="TKT-005", description="Test", cost=0.75)

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("COST_EXCEEDED" in v for v in violations)

    def test_check_thresholds_retries_exceeded(self, orch):
        """check_thresholds() should detect retry violations."""
        orch.thresholds.worker_max_retries = 3

        ticket = Ticket(id="TKT-006", description="Test", retries=5)

        violations = orch.check_thresholds(ticket)

        assert len(violations) > 0
        assert any("RETRIES_EXCEEDED" in v for v in violations)

    def test_check_thresholds_no_violations(self, orch):
        """check_thresholds() should return empty list if no violations."""
        ticket = Ticket(
            id="TKT-007",
            description="Test",
            started_at=datetime.now(),
            turns=10,
            cost=0.25,
            retries=1,
        )

        violations = orch.check_thresholds(ticket)

        assert len(violations) == 0

    def test_check_thresholds_multiple_violations(self, orch):
        """check_thresholds() should detect multiple violations at once."""
        orch.thresholds.ticket_max_minutes = 5
        orch.thresholds.ticket_max_dollars = 0.50
        orch.thresholds.worker_max_turns = 10

        past_time = datetime.now() - timedelta(minutes=10)
        ticket = Ticket(
            id="TKT-MULTI",
            description="Test",
            started_at=past_time,
            cost=1.00,
            turns=20,
        )

        violations = orch.check_thresholds(ticket)

        assert len(violations) >= 3


# =============================================================================
# Orchestrator Completion Tests
# =============================================================================


class TestOrchestratorCompletion:
    """Tests for Orchestrator ticket completion."""

    def test_complete_ticket(self, orch):
        """complete_ticket() should mark ticket as complete."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.complete_ticket(ticket)

        assert ticket.status == TicketStatus.COMPLETE
        assert ticket.completed_at is not None

    def test_fail_ticket(self, orch):
        """fail_ticket() should mark ticket as failed."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.fail_ticket(ticket, "Test error")

        assert ticket.status == TicketStatus.FAILED
        assert ticket.completed_at is not None

    def test_abort_ticket(self, orch):
        """abort_ticket() should mark ticket as aborted."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.abort_ticket(ticket, "Threshold exceeded")

        assert ticket.status == TicketStatus.ABORTED
        assert ticket.completed_at is not None

    def test_complete_ticket_saves_to_plates(self, orch, orch_dirs):
        """complete_ticket() should save to success plates."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.complete_ticket(ticket)

        plate_file = orch_dirs / "plates" / "success" / f"{ticket.id}.json"
        assert plate_file.exists()

    def test_fail_ticket_saves_to_failed_plates(self, orch, orch_dirs):
        """fail_ticket() should save to failed plates."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.fail_ticket(ticket, "Test error")

        plate_file = orch_dirs / "plates" / "failed" / f"{ticket.id}.json"
        assert plate_file.exists()

    def test_abort_ticket_saves_reason(self, orch, orch_dirs):
        """abort_ticket() should save abort reason in ticket data."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.abort_ticket(ticket, "Cost exceeded limit")

        plate_file = orch_dirs / "plates" / "failed" / f"{ticket.id}.json"
        data = json.loads(plate_file.read_text())
        assert data["abort_reason"] == "Cost exceeded limit"

    def test_fail_ticket_saves_error(self, orch, orch_dirs):
        """fail_ticket() should save error in ticket data."""
        ticket = orch.create_ticket("Test task", priority="P2")
        orch.route_ticket(ticket)
        orch.fail_ticket(ticket, "Connection timeout")

        plate_file = orch_dirs / "plates" / "failed" / f"{ticket.id}.json"
        data = json.loads(plate_file.read_text())
        assert data["error"] == "Connection timeout"


# =============================================================================
# Orchestrator Deadlock Detection Tests
# =============================================================================


class TestOrchestratorDeadlockDetection:
    """Tests for Orchestrator deadlock detection."""

    def test_detect_deadlocks_no_cycles(self, orch, orch_dirs):
        """detect_deadlocks() should return empty list if no cycles."""
        blocked_dir = orch_dirs / "tickets" / "blocked"
        blocked_dir.mkdir(parents=True, exist_ok=True)

        ticket1 = {"id": "TKT-001", "dependencies": []}
        ticket2 = {"id": "TKT-002", "dependencies": ["TKT-001"]}

        (blocked_dir / "TKT-001.json").write_text(json.dumps(ticket1))
        (blocked_dir / "TKT-002.json").write_text(json.dumps(ticket2))

        cycles = orch.detect_deadlocks()

        assert len(cycles) == 0

    def test_detect_deadlocks_circular_dependency(self, orch, orch_dirs):
        """detect_deadlocks() should detect circular dependencies."""
        blocked_dir = orch_dirs / "tickets" / "blocked"
        blocked_dir.mkdir(parents=True, exist_ok=True)

        ticket1 = {"id": "TKT-001", "dependencies": ["TKT-002"]}
        ticket2 = {"id": "TKT-002", "dependencies": ["TKT-001"]}

        (blocked_dir / "TKT-001.json").write_text(json.dumps(ticket1))
        (blocked_dir / "TKT-002.json").write_text(json.dumps(ticket2))

        cycles = orch.detect_deadlocks()

        assert len(cycles) > 0

    def test_detect_deadlocks_empty_dir(self, orch, orch_dirs):
        """detect_deadlocks() should return empty for no blocked tickets."""
        cycles = orch.detect_deadlocks()
        assert len(cycles) == 0


# =============================================================================
# Orchestrator Helper Tests
# =============================================================================


class TestOrchestratorHelpers:
    """Tests for Orchestrator helper methods."""

    def test_find_ticket_path_pending(self, orch, orch_dirs):
        """_find_ticket_path() should find ticket in pending."""
        ticket = orch.create_ticket("Test", priority="P2")
        path = orch._find_ticket_path(ticket.id)

        assert path is not None
        assert path.exists()

    def test_find_ticket_path_not_found(self, orch):
        """_find_ticket_path() should return None for missing ticket."""
        path = orch._find_ticket_path("TKT-NONEXISTENT")
        assert path is None

    def test_check_heartbeats_empty(self, orch, orch_dirs):
        """check_heartbeats() should return empty with no heartbeat files."""
        stale = orch.check_heartbeats()
        assert stale == []

    def test_check_heartbeats_stale(self, orch, orch_dirs):
        """check_heartbeats() should detect stale workers."""
        health_dir = orch_dirs / "health"
        health_dir.mkdir(parents=True, exist_ok=True)

        old_time = (datetime.now() - timedelta(seconds=300)).isoformat()
        hb_data = {
            "worker_id": "worker-stale",
            "last_beat": old_time,
        }
        (health_dir / "worker-stale.json").write_text(json.dumps(hb_data))

        stale = orch.check_heartbeats()
        assert "worker-stale" in stale

    def test_get_status(self, orch, orch_dirs):
        """get_status() should return dict with expected keys."""
        status = orch.get_status()

        assert "tickets" in status
        assert "plates" in status
        assert "thresholds" in status
        assert isinstance(status["tickets"]["pending"], int)

    def test_extract_learning_success(self, orch):
        """_extract_learning() should format success learning."""
        now = datetime.now()
        ticket = Ticket(
            id="TKT-LEARN",
            description="Test task",
            station="builder",
            priority=Priority.P1,
            started_at=now,
            completed_at=now,
            cost=0.10,
            turns=5,
        )

        learning = orch._extract_learning(ticket, success=True)
        assert "Success" in learning
        assert "builder" in learning

    def test_extract_learning_failure(self, orch):
        """_extract_learning() should format failure with error."""
        ticket = Ticket(
            id="TKT-FAIL",
            description="Broken task",
            station="verifier",
            priority=Priority.P0,
        )

        learning = orch._extract_learning(ticket, success=False, error="Timeout")
        assert "Failed" in learning
        assert "Timeout" in learning


# =============================================================================
# Run Tests
# =============================================================================


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
