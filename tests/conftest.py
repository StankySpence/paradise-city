"""
Comprehensive Test Suite for Paradise City

This conftest provides shared fixtures and utilities for all tests.
Target: 90%+ coverage
"""

import asyncio
import os
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is on path
_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))


# =============================================================================
# Path Fixtures
# =============================================================================


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def mock_home_dir(temp_dir: Path) -> Generator[Path, None, None]:
    """Mock the home directory for isolated tests."""
    with patch.dict(os.environ, {"HOME": str(temp_dir)}):
        with patch.object(Path, "home", return_value=temp_dir):
            yield temp_dir


@pytest.fixture
def paradise_root() -> Path:
    """Return the Paradise City project root."""
    return Path(__file__).resolve().parent.parent


# =============================================================================
# Mock Data Fixtures
# =============================================================================


@pytest.fixture
def sample_ticket_data() -> dict:
    """Sample ticket data for testing."""
    return {
        "id": "TKT-TEST-001",
        "title": "Test Ticket",
        "description": "This is a test ticket for unit testing",
        "status": "pending",
        "priority": "P2",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


@pytest.fixture
def sample_directive_data() -> dict:
    """Sample directive data for testing."""
    return {
        "id": "DIR-TEST-001",
        "type": "implement",
        "target_building": "factory",
        "description": "Add test feature",
        "context": {"test": True},
        "priority": "P2",
        "status": "issued",
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }


@pytest.fixture
def sample_swarm_config() -> dict:
    """Sample swarm configuration for testing."""
    return {
        "profile": "test_profile",
        "agents": [
            {
                "agent_id": f"agent-{uuid.uuid4().hex[:8]}",
                "provider": "claude",
                "model": "sonnet",
                "mode_id": 21,
                "role": "tester",
                "focus": "unit testing",
            }
        ],
        "consensus_type": "majority",
    }


@pytest.fixture
def sample_research_query() -> dict:
    """Sample research query for testing."""
    return {
        "query": "What is Paradise City?",
        "backend": "brave",
        "context": "Testing the research module",
        "max_results": 5,
    }


@pytest.fixture
def sample_notification_data() -> dict:
    """Sample notification data for testing."""
    return {
        "id": f"NOTIF-{uuid.uuid4().hex[:8].upper()}",
        "title": "Test Notification",
        "message": "This is a test notification",
        "severity": "info",
        "notification_type": "custom",
        "building": "factory",
        "source": "test",
        "timestamp": datetime.now().isoformat(),
    }


# =============================================================================
# Async Fixtures
# =============================================================================


@pytest.fixture
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def async_client():
    """Mock async HTTP client."""
    mock = MagicMock()
    mock.get = MagicMock(
        return_value=MagicMock(
            __aenter__=MagicMock(
                return_value=MagicMock(status=200, json=MagicMock(return_value={"success": True}))
            ),
            __aexit__=MagicMock(return_value=False),
        )
    )
    return mock


# =============================================================================
# Mock Building Fixtures
# =============================================================================


@pytest.fixture
def mock_factory() -> MagicMock:
    """Mock Factory building."""
    mock = MagicMock()
    mock.name = "factory"
    mock.route_ticket = MagicMock(return_value="TKT-001")
    mock.get_status = MagicMock(return_value={"active_tickets": 0})
    return mock


@pytest.fixture
def mock_library() -> MagicMock:
    """Mock Library building."""
    mock = MagicMock()
    mock.name = "library"
    mock.research = MagicMock(return_value={"results": ["test result"]})
    return mock


@pytest.fixture
def mock_museum() -> MagicMock:
    """Mock Museum building."""
    mock = MagicMock()
    mock.name = "museum"
    mock.generate_map = MagicMock(return_value="ASCII map")
    return mock


@pytest.fixture
def mock_testtrack() -> MagicMock:
    """Mock Test Track building."""
    mock = MagicMock()
    mock.name = "test_track"
    mock.queue_test = MagicMock(return_value="TEST-001")
    mock.get_results = MagicMock(return_value={"passed": True})
    return mock


@pytest.fixture
def mock_repairshop() -> MagicMock:
    """Mock Repair Shop building."""
    mock = MagicMock()
    mock.name = "repair_shop"
    mock.intake_case = MagicMock(return_value="CASE-001")
    mock.diagnose = MagicMock(return_value={"fixes": []})
    return mock


@pytest.fixture
def mock_immigration() -> MagicMock:
    """Mock Immigration building."""
    mock = MagicMock()
    mock.name = "immigration"
    mock.spawn_swarm = MagicMock(return_value="SWARM-001")
    mock.get_swarm_status = MagicMock(return_value={"status": "running"})
    return mock


@pytest.fixture
def mock_controltower() -> MagicMock:
    """Mock Control Tower building."""
    mock = MagicMock()
    mock.name = "control_tower"
    mock.issue_directive = MagicMock(return_value="DIR-001")
    mock.get_status = MagicMock(return_value={"active": True})
    return mock


@pytest.fixture
def mock_notifications() -> MagicMock:
    """Mock Notifications building."""
    mock = MagicMock()
    mock.name = "notifications"
    mock.send = MagicMock(return_value=True)
    return mock


@pytest.fixture
def mock_paradise_city(
    mock_factory,
    mock_library,
    mock_museum,
    mock_testtrack,
    mock_repairshop,
    mock_immigration,
    mock_controltower,
    mock_notifications,
) -> MagicMock:
    """Mock Paradise City with all buildings."""
    mock = MagicMock()
    mock.factory = mock_factory
    mock.library = mock_library
    mock.museum = mock_museum
    mock.test_track = mock_testtrack
    mock.repair_shop = mock_repairshop
    mock.immigration = mock_immigration
    mock.control_tower = mock_controltower
    mock.notifications = mock_notifications
    mock.port = MagicMock()
    return mock


# =============================================================================
# Utility Fixtures
# =============================================================================


@pytest.fixture
def mock_datetime_now() -> Generator[datetime, None, None]:
    """Mock datetime.now() for consistent testing."""
    fixed_now = datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    with patch("datetime.datetime") as mock_dt:
        mock_dt.now.return_value = fixed_now
        mock_dt.fromisoformat = datetime.fromisoformat
        yield fixed_now


@pytest.fixture
def capture_logs(caplog) -> Generator[list, None, None]:
    """Capture log output for assertions."""
    caplog.set_level("DEBUG")
    yield caplog.records


# =============================================================================
# Database Fixtures
# =============================================================================


@pytest.fixture
def temp_db_path(temp_dir: Path) -> Path:
    """Create a temporary database path."""
    return temp_dir / "test.db"


@pytest.fixture
def mock_db_connection(temp_db_path: Path) -> Generator[Any, None, None]:
    """Create a mock database connection."""
    import sqlite3

    conn = sqlite3.connect(str(temp_db_path))
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


# =============================================================================
# Environment Fixtures
# =============================================================================


@pytest.fixture
def mock_env_vars() -> Generator[dict, None, None]:
    """Set up mock environment variables."""
    env_vars = {
        "BRAVE_API_KEY": "test-brave-key",
        "TELEGRAM_BOT_TOKEN": "test-telegram-token",
        "TELEGRAM_CHAT_ID": "test-chat-id",
        "SLACK_TOKEN": "test-slack-token",
        "OPENAI_API_KEY": "test-openai-key",
    }
    with patch.dict(os.environ, env_vars, clear=False):
        yield env_vars


# =============================================================================
# Helper Functions
# =============================================================================


def create_mock_response(status: int = 200, json_data: dict = None, text: str = None):
    """Create a mock aiohttp response."""
    mock = MagicMock()
    mock.status = status
    mock.json = MagicMock(return_value=asyncio.Future())
    mock.json.return_value.set_result(json_data or {})
    mock.text = MagicMock(return_value=asyncio.Future())
    mock.text.return_value.set_result(text or "")
    return mock


def async_return(value):
    """Create an async function that returns a value."""

    async def _async_return(*args, **kwargs):
        return value

    return _async_return
