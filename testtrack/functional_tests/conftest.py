"""
Shared pytest fixtures for Paradise City functional tests.

This conftest provides common test fixtures used across all functional tests:
- Temporary state directories
- Mock Grid, Governor, and Trust Manager instances
- Sample data structures (tickets, directives)
"""

import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List
import tempfile
from unittest.mock import MagicMock

import pytest

# Add paradise-city root to Python path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


@pytest.fixture(scope="session")
def tmp_state_dir():
    """
    Session-scoped temporary directory for all state files.

    Yields:
        Path: Temporary directory path that persists for the test session

    Cleanup happens automatically after session ends.
    """
    with tempfile.TemporaryDirectory(prefix="pc_test_") as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def mock_grid():
    """
    Mock Grid instance for pub/sub testing.

    Returns:
        MagicMock: Grid mock with publish, subscribe, get_recent methods.
                  Published events are stored in ._events list for inspection.

    Example:
        >>> grid = mock_grid()
        >>> grid.publish("factory.ticket.created", {"id": "TKT-001"})
        >>> assert len(grid._events) == 1
        >>> assert grid._events[0]["topic"] == "factory.ticket.created"
    """
    grid = MagicMock()
    grid._events: List[Dict[str, Any]] = []

    def publish(topic: str, data: Dict[str, Any]):
        grid._events.append({"topic": topic, "data": data, "timestamp": datetime.now(timezone.utc).isoformat()})

    def get_recent(topic: str, count: int = 10) -> List[Dict[str, Any]]:
        matching = [e for e in grid._events if e["topic"] == topic]
        return matching[-count:]

    grid.publish = MagicMock(side_effect=publish)
    grid.subscribe = MagicMock()
    grid.get_recent = MagicMock(side_effect=get_recent)

    return grid


@pytest.fixture
def mock_governor():
    """
    Mock Governor instance for budget management testing.

    Returns:
        MagicMock: Governor mock with request_spawn, check_budget, record_spend methods.
                  Tracks all calls for verification.

    Example:
        >>> governor = mock_governor()
        >>> result = governor.request_spawn("factory", 0.5, "sonnet")
        >>> assert result is True
        >>> governor.request_spawn.assert_called_once_with("factory", 0.5, "sonnet")
    """
    governor = MagicMock()

    def request_spawn(building: str, cost: float, agent_type: str) -> bool:
        return True

    def check_budget(building: str) -> Dict[str, float]:
        return {
            "remaining": 100.0,
            "utilization_pct": 10.0
        }

    def record_spend(building: str, amount: float):
        pass

    governor.request_spawn = MagicMock(side_effect=request_spawn)
    governor.check_budget = MagicMock(side_effect=check_budget)
    governor.record_spend = MagicMock(side_effect=record_spend)

    return governor


@pytest.fixture
def mock_trust_manager():
    """
    Mock TrustManager instance for trust ladder testing.

    Returns:
        MagicMock: TrustManager mock with get_level, record_outcome, get_all_records methods.
                  Tracks all calls for verification.

    Example:
        >>> trust = mock_trust_manager()
        >>> level = trust.get_level("agent-1")
        >>> assert level == 1
        >>> trust.record_outcome("agent-1", True, "factory")
        >>> trust.record_outcome.assert_called_once()
    """
    trust = MagicMock()

    def get_level(agent_id: str) -> int:
        return 1

    def record_outcome(agent_id: str, success: bool, building: str):
        pass

    def get_all_records() -> List[Dict[str, Any]]:
        return []

    trust.get_level = MagicMock(side_effect=get_level)
    trust.record_outcome = MagicMock(side_effect=record_outcome)
    trust.get_all_records = MagicMock(side_effect=get_all_records)

    return trust


@pytest.fixture
def sample_ticket() -> Dict[str, Any]:
    """
    Sample ticket data structure for testing.

    Returns:
        Dict: Ticket with id, description, priority, building, status, created_at

    Example:
        >>> ticket = sample_ticket()
        >>> assert ticket["id"] == "TKT-001"
        >>> assert ticket["priority"] == "P2"
    """
    return {
        "id": "TKT-001",
        "description": "Test ticket",
        "priority": "P2",
        "building": "factory",
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat()
    }


@pytest.fixture
def sample_directive() -> Dict[str, Any]:
    """
    Sample directive data structure for testing.

    Returns:
        Dict: Directive with id, title, content, priority, source, status

    Example:
        >>> directive = sample_directive()
        >>> assert directive["id"].startswith("DIR-20260210-")
        >>> assert directive["title"] == "Test directive"
    """
    return {
        "id": "DIR-20260210-abc123",
        "title": "Test directive",
        "content": "Improve test coverage",
        "priority": "P2",
        "source": "controltower",
        "status": "active"
    }
