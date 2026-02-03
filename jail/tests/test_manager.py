"""Tests for JailManager."""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from jail.circuit_breaker.breaker import CircuitBreaker, CircuitState
from jail.containers.manager import ContainerConfig, ContainerState, ContainerStatus, JailManager
from jail.containers.policies import get_policy, POLICIES


class TestJailManager:
    """Test JailManager class."""

    def test_init_creates_state_dir(self):
        """Test that JailManager creates state directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            state_dir = Path(tmpdir) / "jail" / "containers"
            manager = JailManager(state_dir=state_dir)
            assert state_dir.exists()

    def test_container_name_prefix(self):
        """Test container names are prefixed correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = JailManager(state_dir=Path(tmpdir))
            name = manager._container_name("test")
            assert name == "jail-test"

    def test_state_file_path(self):
        """Test state file path generation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            state_dir = Path(tmpdir)
            manager = JailManager(state_dir=state_dir)
            path = manager._state_file("mycontainer")
            assert path == state_dir / "mycontainer.json"

    def test_list_containers_empty(self):
        """Test listing containers when none exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = JailManager(state_dir=Path(tmpdir))
            containers = manager.list_containers()
            assert containers == []


class TestSecurityPolicies:
    """Test security policy management."""

    def test_get_default_policy(self):
        """Test getting default policy."""
        policy = get_policy("default")
        assert policy.name == "default"
        assert "ALL" in policy.cap_drop

    def test_get_openclaw_policy(self):
        """Test getting OpenClaw policy."""
        policy = get_policy("openclaw")
        assert policy.name == "openclaw"
        assert policy.network_policy == "openclaw"
        assert "ANTHROPIC_API_KEY" in policy.env_whitelist

    def test_get_research_policy(self):
        """Test getting research policy."""
        policy = get_policy("research")
        assert policy.name == "research"
        assert policy.resource_limits.memory == "8G"

    def test_get_invalid_policy_raises(self):
        """Test that invalid policy name raises ValueError."""
        with pytest.raises(ValueError, match="Unknown policy"):
            get_policy("nonexistent")

    def test_policy_to_docker_args(self):
        """Test policy converts to docker args."""
        policy = get_policy("default")
        args = policy.to_docker_args()
        assert "--cap-drop" in args
        assert "ALL" in args
        assert "--read-only" in args


class TestCircuitBreakerIntegration:
    """Test circuit breaker integration with JailManager."""

    def test_circuit_breaker_initial_state(self):
        """Test circuit breaker starts closed."""
        with tempfile.TemporaryDirectory() as tmpdir:
            breaker = CircuitBreaker(
                name="test-breaker",
                failure_threshold=3,
                state_dir=Path(tmpdir),
            )
            assert breaker.state() == CircuitState.CLOSED
            assert breaker.is_closed()

    def test_circuit_breaker_opens_after_failures(self):
        """Test circuit breaker opens after threshold failures."""
        with tempfile.TemporaryDirectory() as tmpdir:
            breaker = CircuitBreaker(
                name="test-breaker-2",
                failure_threshold=3,
                state_dir=Path(tmpdir),
            )

            breaker.record_failure()
            assert breaker.is_closed()

            breaker.record_failure()
            assert breaker.is_closed()

            breaker.record_failure()
            assert breaker.is_open()

    def test_circuit_breaker_reset(self):
        """Test circuit breaker can be reset."""
        with tempfile.TemporaryDirectory() as tmpdir:
            breaker = CircuitBreaker(
                name="test-breaker-3",
                failure_threshold=3,
                state_dir=Path(tmpdir),
            )

            # Open circuit
            for _ in range(3):
                breaker.record_failure()
            assert breaker.is_open()

            # Reset
            breaker.reset()
            assert breaker.is_closed()


class TestContainerConfig:
    """Test ContainerConfig dataclass."""

    def test_create_config(self):
        """Test creating a container config."""
        config = ContainerConfig(
            name="test-container",
            image="test:latest",
            policy="default",
        )
        assert config.name == "test-container"
        assert config.image == "test:latest"
        assert config.policy == "default"
        assert config.command == []
        assert config.environment == {}

    def test_config_with_command(self):
        """Test config with command."""
        config = ContainerConfig(
            name="runner",
            image="python:3.11",
            command=["python", "-c", "print('hello')"],
        )
        assert config.command == ["python", "-c", "print('hello')"]

    def test_config_with_environment(self):
        """Test config with environment variables."""
        config = ContainerConfig(
            name="worker",
            image="python:3.11",
            environment={"DEBUG": "1", "LANG": "en_US.UTF-8"},
        )
        assert config.environment["DEBUG"] == "1"


class TestContainerStatus:
    """Test ContainerStatus dataclass."""

    def test_status_to_dict(self):
        """Test status serialization."""
        from datetime import datetime, timezone

        status = ContainerStatus(
            name="test",
            container_id="abc123",
            state=ContainerState.RUNNING,
            policy="default",
            image="test:latest",
            created_at=datetime.now(timezone.utc),
        )

        data = status.to_dict()
        assert data["name"] == "test"
        assert data["container_id"] == "abc123"
        assert data["state"] == "running"
        assert data["policy"] == "default"

    def test_status_from_dict(self):
        """Test status deserialization."""
        data = {
            "name": "test",
            "container_id": "xyz789",
            "state": "stopped",
            "policy": "openclaw",
            "image": "python:3.11",
            "created_at": "2026-02-01T10:00:00+00:00",
            "started_at": None,
            "stopped_at": None,
            "quarantine_reason": None,
            "exit_code": None,
            "error_message": None,
        }

        status = ContainerStatus.from_dict(data)
        assert status.name == "test"
        assert status.container_id == "xyz789"
        assert status.state == ContainerState.STOPPED
        assert status.policy == "openclaw"
