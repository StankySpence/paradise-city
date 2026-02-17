"""
Gus Runtime Integration Tests

Tests for the Gus Runtime's operational consciousness.
Includes tests for checkpoint management, building routing,
event handling, and session management.
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Import the module under test
from gus.runtime import (
    CheckpointManager,
    GusRuntime,
    MockBuilding,
    RuntimeContext,
)


class TestRuntimeContext:
    """Tests for RuntimeContext dataclass."""

    def test_context_creation(self):
        """Test creating a runtime context."""
        context = RuntimeContext(
            session_id="sess-001",
            user_id="mayor",
            active_directives=["DIR-001", "DIR-002"],
            working_memory={"key": "value"},
            last_building="factory",
            pending_decisions=[],
            last_checkpoint=datetime.now().isoformat(),
        )
        
        assert context.session_id == "sess-001"
        assert context.user_id == "mayor"
        assert len(context.active_directives) == 2

    def test_context_new_factory(self):
        """Test creating new context with factory method."""
        context = RuntimeContext.new(user_id="test_user")
        
        assert context.user_id == "test_user"
        assert len(context.session_id) == 8  # UUID truncated
        assert context.active_directives == []
        assert context.working_memory == {}

    def test_context_to_dict(self):
        """Test converting context to dictionary."""
        context = RuntimeContext.new(user_id="test")
        
        data = context.__dict__
        
        assert "session_id" in data
        assert "user_id" in data
        assert data["user_id"] == "test"


class TestCheckpointManager:
    """Tests for CheckpointManager."""

    @pytest.fixture
    def manager(self, temp_dir: Path) -> CheckpointManager:
        """Create a CheckpointManager with temp directory."""
        return CheckpointManager(state_dir=temp_dir)

    def test_manager_initialization(self, manager: CheckpointManager):
        """Test CheckpointManager initialization."""
        assert manager.state_dir.exists()
        assert manager.state_file.name == "gus-state.json"
        assert manager.history_file.name == "gus-history.jsonl"

    def test_save_checkpoint(self, manager: CheckpointManager):
        """Test saving a checkpoint."""
        context = RuntimeContext.new(user_id="test")
        
        manager.save(context)
        
        assert manager.state_file.exists()
        assert manager.history_file.exists()

    def test_save_content(self, manager: CheckpointManager):
        """Test checkpoint file contents."""
        context = RuntimeContext.new(user_id="test_user")
        context.active_directives = ["DIR-001"]
        context.last_building = "factory"
        
        manager.save(context)
        
        with open(manager.state_file) as f:
            data = json.load(f)
        
        assert data["user_id"] == "test_user"
        assert data["active_directives"] == ["DIR-001"]
        assert data["last_building"] == "factory"
        assert "last_checkpoint" in data

    def test_load_checkpoint(self, manager: CheckpointManager):
        """Test loading a checkpoint."""
        context = RuntimeContext.new(user_id="test")
        context.working_memory = {"test_key": "test_value"}
        
        manager.save(context)
        loaded = manager.load()
        
        assert loaded is not None
        assert loaded.user_id == "test"
        assert loaded.working_memory["test_key"] == "test_value"

    def test_load_no_checkpoint(self, manager: CheckpointManager):
        """Test loading when no checkpoint exists."""
        loaded = manager.load()
        
        assert loaded is None

    def test_load_corrupted_checkpoint(self, manager: CheckpointManager):
        """Test handling corrupted checkpoint file."""
        # Write invalid JSON
        manager.state_file.write_text("invalid json{{{")
        
        loaded = manager.load()
        
        assert loaded is None

    def test_history_logging(self, manager: CheckpointManager):
        """Test that history is logged on save."""
        context = RuntimeContext.new(user_id="test")
        context.last_building = "factory"
        
        manager.save(context)
        
        with open(manager.history_file) as f:
            lines = f.readlines()
        
        assert len(lines) == 1
        
        history_entry = json.loads(lines[0])
        assert history_entry["event"] == "checkpoint"
        assert history_entry["building"] == "factory"

    def test_multiple_checkpoints(self, manager: CheckpointManager):
        """Test saving multiple checkpoints."""
        for i in range(3):
            context = RuntimeContext.new(user_id="test")
            context.last_building = f"building_{i}"
            manager.save(context)
        
        with open(manager.history_file) as f:
            lines = f.readlines()
        
        assert len(lines) == 3


class TestMockBuilding:
    """Tests for MockBuilding."""

    def test_mock_building_creation(self):
        """Test creating a mock building."""
        building = MockBuilding("test_building")
        
        assert building.name == "test_building"
        assert repr(building) == "MockBuilding(test_building)"


class TestGusRuntime:
    """Tests for GusRuntime."""

    @pytest.fixture
    def mock_city(self):
        """Create a mock Paradise City."""
        return MagicMock()

    @pytest.fixture
    def runtime(self, mock_city, temp_dir: Path) -> GusRuntime:
        """Create a GusRuntime with temp directory."""
        with patch.object(Path, "home", return_value=temp_dir):
            return GusRuntime(city=mock_city)

    def test_runtime_initialization(self, runtime: GusRuntime):
        """Test GusRuntime initialization."""
        assert runtime is not None
        assert runtime.city is not None
        assert runtime.context is not None

    def test_checkpoint_property(self, runtime: GusRuntime):
        """Test checkpoint property."""
        assert runtime.checkpoint is not None
        assert isinstance(runtime.checkpoint, CheckpointManager)

    def test_update_context(self, runtime: GusRuntime):
        """Test updating runtime context."""
        runtime.update_context(
            last_building="library",
            working_memory_update={"research_topic": "AI"},
        )
        
        assert runtime.context.last_building == "library"
        assert runtime.context.working_memory["research_topic"] == "AI"

    def test_add_active_directive(self, runtime: GusRuntime):
        """Test adding an active directive."""
        runtime.add_active_directive("DIR-NEW-001")
        
        assert "DIR-NEW-001" in runtime.context.active_directives

    def test_remove_active_directive(self, runtime: GusRuntime):
        """Test removing an active directive."""
        runtime.add_active_directive("DIR-OLD-001")
        runtime.remove_active_directive("DIR-OLD-001")
        
        assert "DIR-OLD-001" not in runtime.context.active_directives

    def test_get_status(self, runtime: GusRuntime):
        """Test getting runtime status."""
        runtime.context.active_directives = ["DIR-001", "DIR-002"]
        runtime.context.last_building = "factory"
        
        status = runtime.get_status()
        
        assert "session_id" in status
        assert "active_directives" in status
        assert status["active_directives_count"] == 2
        assert status["last_building"] == "factory"


class TestGusRuntimeEventLoop:
    """Tests for GusRuntime event loop."""

    @pytest.fixture
    def mock_city(self):
        """Create a mock Paradise City."""
        return MagicMock()

    @pytest.fixture
    def runtime(self, mock_city, temp_dir: Path) -> GusRuntime:
        """Create a GusRuntime."""
        with patch.object(Path, "home", return_value=temp_dir):
            return GusRuntime(city=mock_city)

    def test_queue_event(self, runtime: GusRuntime):
        """Test queuing an event."""
        event = {"type": "test", "data": {}}
        
        runtime.queue_event(event)
        
        assert len(runtime.event_queue) == 1
        assert runtime.event_queue[0] == event


class TestGusRuntimeErrorHandling:
    """Tests for GusRuntime error handling."""

    @pytest.fixture
    def mock_city(self):
        """Create a mock Paradise City."""
        return MagicMock()

    @pytest.fixture
    def runtime(self, mock_city, temp_dir: Path) -> GusRuntime:
        """Create a GusRuntime."""
        with patch.object(Path, "home", return_value=temp_dir):
            return GusRuntime(city=mock_city)

    def test_checkpoint_save_failure(self, runtime: GusRuntime):
        """Test handling checkpoint save failure."""
        with patch.object(runtime.checkpoint, 'save', side_effect=IOError("Disk full")):
            # Should not raise exception
            runtime.add_active_directive("DIR-001")


class TestGusRuntimeIntegration:
    """Integration tests for GusRuntime workflows."""

    @pytest.fixture
    def mock_city(self):
        """Create a mock Paradise City with all buildings."""
        city = MagicMock()
        city.port = MagicMock()
        city.port.process = MagicMock(return_value="Port response")
        city.factory = MagicMock()
        city.factory.process = MagicMock(return_value="Factory response")
        city.library = MagicMock()
        city.library.process = MagicMock(return_value="Library response")
        city.control_tower = MagicMock()
        city.control_tower.process = MagicMock(return_value="Control Tower response")
        return city

    @pytest.fixture
    def runtime(self, mock_city, temp_dir: Path) -> GusRuntime:
        """Create a GusRuntime."""
        with patch.object(Path, "home", return_value=temp_dir):
            return GusRuntime(city=mock_city)

    def test_context_persistence(self, runtime: GusRuntime, temp_dir: Path):
        """Test that context is persisted across operations."""
        # Perform operations
        runtime.add_active_directive("DIR-001")
        runtime.update_context(last_building="library")
        
        # Create new runtime (simulating restart)
        with patch.object(Path, "home", return_value=temp_dir):
            new_runtime = GusRuntime(city=MagicMock())
        
        # Verify context was restored
        assert "DIR-001" in new_runtime.context.active_directives
        assert new_runtime.context.last_building == "library"
