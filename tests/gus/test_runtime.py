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
    BuildingRouter,
    CheckpointManager,
    GusRuntime,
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


class TestBuildingRouter:
    """Tests for BuildingRouter."""

    @pytest.fixture
    def mock_city(self):
        """Create a mock Paradise City."""
        city = MagicMock()
        city.port = MagicMock(name="port")
        city.factory = MagicMock(name="factory")
        city.library = MagicMock(name="library")
        city.museum = MagicMock(name="museum")
        city.test_track = MagicMock(name="test_track")
        city.repair_shop = MagicMock(name="repair_shop")
        city.immigration = MagicMock(name="immigration")
        city.control_tower = MagicMock(name="control_tower")
        city.notifications = MagicMock(name="notifications")
        return city

    @pytest.fixture
    def router(self, mock_city) -> BuildingRouter:
        """Create a BuildingRouter."""
        return BuildingRouter(mock_city)

    def test_router_initialization(self, router: BuildingRouter):
        """Test BuildingRouter initialization."""
        assert router.city is not None
        assert len(router.buildings) > 0

    def test_discover_buildings(self, router: BuildingRouter):
        """Test building discovery."""
        buildings = router._discover_buildings()
        
        assert "factory" in buildings
        assert "library" in buildings
        assert "museum" in buildings
        assert "test_track" in buildings

    def test_route_directive_to_factory(self, router: BuildingRouter):
        """Test routing implementation directive to factory."""
        directive = {"text": "implement new feature for auth"}
        context = {}
        
        target = router._route_directive(directive, context)
        
        assert target == "factory"

    def test_route_directive_to_library(self, router: BuildingRouter):
        """Test routing research directive to library."""
        directive = {"text": "research Python async patterns"}
        context = {}
        
        target = router._route_directive(directive, context)
        
        assert target == "library"

    def test_route_directive_to_museum(self, router: BuildingRouter):
        """Test routing visualization directive to museum."""
        directive = {"text": "create diagram of system architecture"}
        context = {}
        
        target = router._route_directive(directive, context)
        
        assert target == "museum"

    def test_route_directive_to_repairshop(self, router: BuildingRouter):
        """Test routing fix directive to repair shop."""
        directive = {"text": "fix the bug in authentication"}
        context = {}
        
        target = router._route_directive(directive, context)
        
        assert target == "repair_shop"

    def test_route_directive_to_immigration(self, router: BuildingRouter):
        """Test routing complex directive to immigration."""
        directive = {"text": "analyze and refactor codebase"}
        context = {"complexity": 8}
        
        target = router._route_directive(directive, context)
        
        assert target == "immigration"

    def test_route_message_to_port(self, router: BuildingRouter):
        """Test routing simple question to port."""
        message = {"text": "What is the weather?"}
        context = {}
        
        target = router._route_message(message, context)
        
        assert target == "port"

    def test_route_message_to_control_tower(self, router: BuildingRouter):
        """Test routing complex message to control tower."""
        message = {"text": "Plan the next sprint"}
        context = {"complexity": 6}
        
        target = router._route_message(message, context)
        
        assert target == "control_tower"

    def test_route_alert_critical(self, router: BuildingRouter):
        """Test routing critical alert to control tower."""
        alert = {"severity": "critical", "message": "System failure"}
        context = {}
        
        target = router._route_alert(alert, context)
        
        assert target == "control_tower"

    def test_route_alert_info(self, router: BuildingRouter):
        """Test routing info alert to notifications."""
        alert = {"severity": "info", "message": "Daily report"}
        context = {}
        
        target = router._route_alert(alert, context)
        
        assert target == "notifications"

    def test_route_files_python(self, router: BuildingRouter):
        """Test routing Python file changes to test track."""
        changes = ["src/main.py", "src/utils.py"]
        context = {}
        
        target = router._route_files(changes, context)
        
        assert target == "test_track"

    def test_route_default(self, router: BuildingRouter):
        """Test default routing."""
        data = {}
        context = {}
        
        target = router._route_default(data, context)
        
        assert target == "factory"

    def test_route_event_dispatch(self, router: BuildingRouter):
        """Test event routing dispatch."""
        # Test directive event
        result = router.route("directive", {"text": "test"}, {})
        assert result in router.buildings.keys()
        
        # Test message event
        result = router.route("message", {"text": "test"}, {})
        assert result in router.buildings.keys()
        
        # Test alert event
        result = router.route("alert", {"severity": "info"}, {})
        assert result in router.buildings.keys()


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
        assert runtime.router is not None

    def test_runtime_loads_existing_checkpoint(self, mock_city, temp_dir: Path):
        """Test that runtime loads existing checkpoint."""
        # Create a checkpoint first
        checkpoint_dir = temp_dir / ".paradise-city"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        
        context = RuntimeContext.new(user_id="existing_user")
        context.active_directives = ["DIR-001"]
        
        state_file = checkpoint_dir / "gus-state.json"
        with open(state_file, 'w') as f:
            json.dump(context.__dict__, f)
        
        with patch.object(Path, "home", return_value=temp_dir):
            runtime = GusRuntime(city=mock_city)
        
        assert runtime.context.user_id == "existing_user"
        assert runtime.context.active_directives == ["DIR-001"]

    def test_checkpoint_property(self, runtime: GusRuntime):
        """Test checkpoint property."""
        assert runtime.checkpoint is not None
        assert isinstance(runtime.checkpoint, CheckpointManager)

    def test_handle_directive(self, runtime: GusRuntime):
        """Test handling a directive."""
        directive = {
            "text": "implement new feature",
            "priority": "P2",
        }
        
        with patch.object(runtime.router, 'route', return_value="factory"):
            with patch.object(runtime, '_dispatch_to_building') as mock_dispatch:
                result = runtime.handle_directive(directive)
                
                mock_dispatch.assert_called_once()

    def test_handle_message(self, runtime: GusRuntime):
        """Test handling a user message."""
        message = {
            "text": "What can you do?",
            "user_id": "test_user",
        }
        
        with patch.object(runtime.router, 'route', return_value="port"):
            with patch.object(runtime, '_dispatch_to_building') as mock_dispatch:
                result = runtime.handle_message(message)
                
                mock_dispatch.assert_called_once()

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

    @pytest.mark.asyncio
    async def test_process_event(self, runtime: GusRuntime):
        """Test processing a single event."""
        event = {
            "type": "message",
            "data": {"text": "Hello"},
            "context": {},
        }
        
        with patch.object(runtime.router, 'route', return_value="port"):
            with patch.object(runtime, '_dispatch_to_building', return_value="response"):
                result = await runtime.process_event(event)
                
                assert result == "response"

    @pytest.mark.asyncio
    async def test_run_single_iteration(self, runtime: GusRuntime):
        """Test running a single event loop iteration."""
        event = {
            "type": "directive",
            "data": {"text": "Do something"},
            "context": {},
        }
        
        runtime.event_queue = [event]
        
        with patch.object(runtime, 'process_event', return_value="done") as mock_process:
            with patch.object(runtime.checkpoint, 'save'):
                await runtime.run_single_iteration()
                
                mock_process.assert_called_once_with(event)

    def test_queue_event(self, runtime: GusRuntime):
        """Test queuing an event."""
        event = {"type": "test", "data": {}}
        
        runtime.queue_event(event)
        
        assert len(runtime.event_queue) == 1
        assert runtime.event_queue[0] == event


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

    def test_full_workflow_directive(self, runtime: GusRuntime, mock_city):
        """Test full workflow for a directive."""
        directive = {"text": "implement feature X"}
        
        # Route to factory
        result = runtime.handle_directive(directive)
        
        # Verify checkpoint was saved
        loaded = runtime.checkpoint.load()
        assert loaded is not None

    def test_full_workflow_message(self, runtime: GusRuntime, mock_city):
        """Test full workflow for a message."""
        message = {"text": "What is the status?"}
        
        # Route to appropriate building
        result = runtime.handle_message(message)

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

    def test_handle_unknown_event_type(self, runtime: GusRuntime):
        """Test handling unknown event type."""
        event = {"type": "unknown", "data": {}}
        
        with patch.object(runtime.router, 'route', return_value="factory"):
            result = runtime.handle_event(event)
            
            assert result is not None

    def test_dispatch_to_missing_building(self, runtime: GusRuntime):
        """Test dispatching to a missing building."""
        with patch.object(runtime.router, 'route', return_value="nonexistent"):
            result = runtime._dispatch_to_building("nonexistent", {})
            
            assert result is None

    def test_building_error_recovery(self, runtime: GusRuntime, mock_city):
        """Test recovery from building error."""
        mock_city.factory.process = MagicMock(side_effect=Exception("Building error"))
        
        with patch.object(runtime.router, 'route', return_value="factory"):
            # Should not raise exception
            result = runtime.handle_directive({"text": "test"})

    def test_checkpoint_save_failure(self, runtime: GusRuntime):
        """Test handling checkpoint save failure."""
        with patch.object(runtime.checkpoint, 'save', side_effect=IOError("Disk full")):
            # Should not raise exception
            runtime.add_active_directive("DIR-001")
