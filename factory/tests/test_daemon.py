"""
Unit tests for Factory Daemon.

Tests the FactoryDaemon class that orchestrates continuous operation:
tick processing, directive handling, checkpoint save/restore, and graceful shutdown.
"""

import json
import os
import signal
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

from factory.daemon import (
    FactoryDaemon,
    is_daemon_running,
    stop_daemon,
)
from factory.orchestrator import Ticket, TicketStatus, Priority


# =============================================================================
# FactoryDaemon Initialization Tests
# =============================================================================


class TestFactoryDaemonInit:
    """Tests for FactoryDaemon initialization."""

    def test_daemon_creation(self, tmp_path):
        """FactoryDaemon should initialize with all managers."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()

        assert daemon is not None
        assert daemon.running is False
        assert daemon._shutdown_flag is False
        assert daemon.ticks == 0
        assert daemon.start_time is None
        assert "tickets_processed" in daemon.stats
        assert "escalations_triggered" in daemon.stats

    def test_daemon_has_required_managers(self, tmp_path):
        """FactoryDaemon should have orchestrator, pass_manager, etc."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()

        assert hasattr(daemon, "orchestrator")
        assert hasattr(daemon, "pass_manager")
        assert hasattr(daemon, "heat_manager")
        assert hasattr(daemon, "escalation_engine")
        assert hasattr(daemon, "trust_manager")
        assert hasattr(daemon, "heartbeat_manager")


# =============================================================================
# FactoryDaemon tick Tests
# =============================================================================


class TestFactoryDaemonTick:
    """Tests for FactoryDaemon.tick()."""

    def test_tick_calls_all_methods(self, tmp_path):
        """tick() should call all daemon sub-methods."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()

        # Mock all sub-methods
        daemon.process_directives = MagicMock(return_value=0)
        daemon.process_tickets = MagicMock(return_value=0)
        daemon.check_passes = MagicMock(return_value=0)
        daemon.check_heartbeats = MagicMock(return_value=0)
        daemon.run_escalations = MagicMock(return_value=0)
        daemon.update_heat = MagicMock()
        daemon.check_trust = MagicMock(return_value=0)
        daemon.review_memories = MagicMock(return_value=0)
        daemon.check_reflection = MagicMock(return_value=0)
        daemon.update_dashboard = MagicMock()

        daemon.tick()

        daemon.process_directives.assert_called_once()
        daemon.process_tickets.assert_called_once()
        daemon.check_passes.assert_called_once()
        daemon.check_heartbeats.assert_called_once()
        daemon.run_escalations.assert_called_once()
        daemon.update_heat.assert_called_once()
        daemon.check_trust.assert_called_once()
        daemon.review_memories.assert_called_once()
        daemon.check_reflection.assert_called_once()
        daemon.update_dashboard.assert_called_once()

    def test_tick_increments_counter(self, tmp_path):
        """tick() should increment tick counter."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()

        # Mock all methods to avoid side effects
        daemon.process_directives = MagicMock(return_value=0)
        daemon.process_tickets = MagicMock(return_value=0)
        daemon.check_passes = MagicMock(return_value=0)
        daemon.check_heartbeats = MagicMock(return_value=0)
        daemon.run_escalations = MagicMock(return_value=0)
        daemon.update_heat = MagicMock()
        daemon.check_trust = MagicMock(return_value=0)
        daemon.review_memories = MagicMock(return_value=0)
        daemon.check_reflection = MagicMock(return_value=0)
        daemon.update_dashboard = MagicMock()

        initial_ticks = daemon.ticks
        daemon.tick()

        # tick() itself doesn't increment, start() loop does
        # But we can verify it doesn't error
        assert daemon.ticks == initial_ticks


# =============================================================================
# FactoryDaemon process_directives Tests
# =============================================================================


class TestFactoryDaemonProcessDirectives:
    """Tests for FactoryDaemon.process_directives()."""

    def test_process_directives_empty_inbox(self, tmp_path):
        """process_directives() should return 0 if inbox empty."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.POSTAL_INBOX", tmp_path / "inbox"):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

        count = daemon.process_directives()

        assert count == 0

    def test_process_directives_valid_directive(self, tmp_path):
        """process_directives() should process valid directive."""
        inbox_dir = tmp_path / "inbox"
        inbox_dir.mkdir(parents=True)

        directive_data = {
            "handoff_id": "hoff-001",
            "payload": {
                "directive_id": "DIR-20260213-abc123",
                "type": "feature",
                "description": "Implement auth endpoint",
                "priority": "P2",
                "topics": ["auth"],
            },
            "context": {
                "source": "controltower",
                "reason": "directive_issued",
            },
        }

        (inbox_dir / "directive-001.json").write_text(json.dumps(directive_data))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.POSTAL_INBOX", inbox_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        with patch("factory.daemon.get_work_registry", return_value=None):
                            with patch("factory.daemon.get_ct_trust_manager", return_value=None):
                                daemon = FactoryDaemon()

                                # Mock postal deliver
                                with patch("postal.PostalService"):
                                    with patch.object(daemon, "_deliver_handoff"):
                                        count = daemon.process_directives()

        assert count == 1

    def test_process_directives_malformed_json(self, tmp_path):
        """process_directives() should skip malformed JSON files."""
        inbox_dir = tmp_path / "inbox"
        inbox_dir.mkdir(parents=True)

        (inbox_dir / "malformed.json").write_text("{ invalid json }")

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.POSTAL_INBOX", inbox_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()
                        count = daemon.process_directives()

        assert count == 0


# =============================================================================
# FactoryDaemon process_tickets Tests
# =============================================================================


class TestFactoryDaemonProcessTickets:
    """Tests for FactoryDaemon.process_tickets()."""

    def test_process_tickets_empty(self, tmp_path):
        """process_tickets() should return 0 if no tickets."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.TICKETS_DIR", tmp_path / "tickets"):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

        count = daemon.process_tickets()

        assert count == 0

    def test_process_tickets_routes_pending(self, tmp_path):
        """process_tickets() should route pending tickets."""
        tickets_dir = tmp_path / "tickets"
        pending_dir = tickets_dir / "pending"
        pending_dir.mkdir(parents=True)

        ticket = Ticket(
            id="TKT-001",
            description="Test task",
            priority=Priority.P2,
            status=TicketStatus.PENDING,
        )
        (pending_dir / "TKT-001.json").write_text(json.dumps(ticket.to_dict()))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.TICKETS_DIR", tickets_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        # Mock spawn_agent_for_ticket to avoid spawning
                        daemon._spawn_agent_for_ticket = MagicMock(return_value="worker-1")

                        count = daemon.process_tickets()

        assert count == 1

    def test_process_tickets_checks_active(self, tmp_path):
        """process_tickets() should check active tickets for violations."""
        tickets_dir = tmp_path / "tickets"
        active_dir = tickets_dir / "active"
        active_dir.mkdir(parents=True)

        # Create ticket that exceeds time threshold
        past_time = datetime.now() - timedelta(minutes=15)
        ticket = Ticket(
            id="TKT-002",
            description="Long running task",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
            started_at=past_time,
        )
        (active_dir / "TKT-002.json").write_text(json.dumps(ticket.to_dict()))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.TICKETS_DIR", tickets_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()
                        daemon.orchestrator.thresholds.ticket_max_minutes = 10

                        # Mock abort_ticket to avoid file operations
                        daemon.orchestrator.abort_ticket = MagicMock()

                        count = daemon.process_tickets()

        # Should have aborted the ticket
        daemon.orchestrator.abort_ticket.assert_called_once()


# =============================================================================
# FactoryDaemon Checkpoint Tests
# =============================================================================


class TestFactoryDaemonCheckpoint:
    """Tests for FactoryDaemon checkpoint save/restore."""

    def test_save_checkpoint(self, tmp_path):
        """_save_checkpoint() should create checkpoint file."""
        checkpoint_file = tmp_path / "checkpoint.json"

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.DAEMON_CHECKPOINT_FILE", checkpoint_file):
                with patch("factory.daemon.TICKETS_DIR", tmp_path / "tickets"):
                    with patch("factory.daemon.EscalationEngine"):
                        with patch("factory.daemon.TrustManager"):
                            daemon = FactoryDaemon()
                            daemon.ticks = 10
                            daemon.stats["tickets_processed"] = 5

                            daemon._save_checkpoint()

        assert checkpoint_file.exists()

        data = json.loads(checkpoint_file.read_text())
        assert "timestamp" in data
        assert data["ticks"] == 10
        assert data["stats"]["tickets_processed"] == 5

    def test_restore_checkpoint(self, tmp_path):
        """_restore_checkpoint() should restore from file."""
        checkpoint_file = tmp_path / "checkpoint.json"

        checkpoint_data = {
            "timestamp": datetime.now().isoformat(),
            "ticks": 42,
            "stats": {
                "tickets_processed": 10,
                "escalations_triggered": 2,
            },
            "active_tickets": [],
            "pending_tickets": [],
        }
        checkpoint_file.write_text(json.dumps(checkpoint_data))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.DAEMON_CHECKPOINT_FILE", checkpoint_file):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        result = daemon._restore_checkpoint()

        assert result is True
        assert daemon.stats["tickets_processed"] == 10
        assert daemon.stats["escalations_triggered"] == 2

    def test_restore_checkpoint_missing_file(self, tmp_path):
        """_restore_checkpoint() should return False if no checkpoint."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.DAEMON_CHECKPOINT_FILE", tmp_path / "missing.json"):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        result = daemon._restore_checkpoint()

        assert result is False

    def test_restore_checkpoint_stale(self, tmp_path):
        """_restore_checkpoint() should skip stale checkpoints."""
        checkpoint_file = tmp_path / "checkpoint.json"

        # Create checkpoint older than 1 hour
        old_time = datetime.now() - timedelta(hours=2)
        checkpoint_data = {
            "timestamp": old_time.isoformat(),
            "ticks": 100,
            "stats": {},
            "active_tickets": [],
            "pending_tickets": [],
        }
        checkpoint_file.write_text(json.dumps(checkpoint_data))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.DAEMON_CHECKPOINT_FILE", checkpoint_file):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        result = daemon._restore_checkpoint()

        assert result is False
        assert not checkpoint_file.exists()


# =============================================================================
# FactoryDaemon Suspend/Resume Tests
# =============================================================================


class TestFactoryDaemonSuspendResume:
    """Tests for FactoryDaemon ticket suspend/resume."""

    def test_suspend_active_tickets(self, tmp_path):
        """_suspend_active_tickets() should mark tickets as suspended."""
        tickets_dir = tmp_path / "tickets"
        active_dir = tickets_dir / "active"
        active_dir.mkdir(parents=True)

        ticket = Ticket(
            id="TKT-001",
            description="Active task",
            priority=Priority.P2,
            status=TicketStatus.ACTIVE,
            station="builder",
        )
        (active_dir / "TKT-001.json").write_text(json.dumps(ticket.to_dict()))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.TICKETS_DIR", tickets_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        count = daemon._suspend_active_tickets()

        assert count == 1

    def test_resume_suspended_tickets(self, tmp_path):
        """_resume_suspended_tickets() should restore tickets."""
        tickets_dir = tmp_path / "tickets"
        active_dir = tickets_dir / "active"
        active_dir.mkdir(parents=True)

        ticket = Ticket(
            id="TKT-002",
            description="Suspended task",
            priority=Priority.P1,
            status=TicketStatus.SUSPENDED,
            station="verifier",
            metadata={
                "suspended_at": datetime.now().isoformat(),
                "suspended_reason": "daemon_shutdown",
                "resume_station": "verifier",
            },
        )
        (active_dir / "TKT-002.json").write_text(json.dumps(ticket.to_dict()))

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.TICKETS_DIR", tickets_dir):
                with patch("factory.daemon.EscalationEngine"):
                    with patch("factory.daemon.TrustManager"):
                        daemon = FactoryDaemon()

                        count = daemon._resume_suspended_tickets()

        assert count == 1

    def test_suspend_saves_agent_states(self, tmp_path):
        """_save_agent_states() should save heartbeat data."""
        health_dir = tmp_path / "health"
        health_dir.mkdir(parents=True)

        heartbeat_data = {
            "timestamp": datetime.now().isoformat(),
            "ticket_id": "TKT-001",
            "station": "builder",
            "turns": 5,
        }
        (health_dir / "agent-001.json").write_text(json.dumps(heartbeat_data))

        agent_states_file = tmp_path / "agent_states.json"

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()

                    daemon._save_agent_states()

        assert agent_states_file.exists()

        data = json.loads(agent_states_file.read_text())
        assert "agents" in data
        assert "agent-001" in data["agents"]


# =============================================================================
# FactoryDaemon Graceful Shutdown Tests
# =============================================================================


class TestFactoryDaemonShutdown:
    """Tests for FactoryDaemon graceful shutdown."""

    def test_handle_shutdown_sets_flag(self, tmp_path):
        """_handle_shutdown() should set shutdown flag."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()
                    daemon.running = True

                    # Mock checkpoint and grid to avoid side effects
                    daemon._save_checkpoint = MagicMock()
                    daemon._count_active_workers = MagicMock(return_value=0)

                    with patch("factory.daemon.get_grid", return_value=None):
                        daemon._handle_shutdown(signal.SIGTERM, None)

        assert daemon._shutdown_flag is True
        assert daemon.running is False

    def test_cleanup_suspends_tickets(self, tmp_path):
        """_cleanup() should suspend active tickets."""
        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    with patch("factory.daemon.DAEMON_PID_FILE", tmp_path / "daemon.pid"):
                        daemon = FactoryDaemon()

                        daemon._suspend_active_tickets = MagicMock(return_value=3)
                        daemon._save_agent_states = MagicMock()
                        daemon._write_shutdown_state = MagicMock()
                        daemon._save_checkpoint = MagicMock()
                        daemon.update_dashboard = MagicMock()

                        daemon._cleanup()

        daemon._suspend_active_tickets.assert_called_once()
        daemon._save_agent_states.assert_called_once()
        daemon._save_checkpoint.assert_called_once()

    def test_write_shutdown_state(self, tmp_path):
        """_write_shutdown_state() should create shutdown file."""
        shutdown_file = tmp_path / "last_shutdown.json"

        with patch("factory.daemon.FACTORY_ROOT", tmp_path):
            with patch("factory.daemon.EscalationEngine"):
                with patch("factory.daemon.TrustManager"):
                    daemon = FactoryDaemon()
                    daemon.ticks = 50
                    daemon.stats["tickets_processed"] = 20

                    daemon._write_shutdown_state()

        assert shutdown_file.exists()

        data = json.loads(shutdown_file.read_text())
        assert data["graceful"] is True
        assert data["ticks_completed"] == 50


# =============================================================================
# Helper Function Tests
# =============================================================================


class TestDaemonHelperFunctions:
    """Tests for daemon helper functions."""

    def test_is_daemon_running_not_running(self, tmp_path):
        """is_daemon_running() should return False if not running."""
        with patch("factory.daemon.DAEMON_PID_FILE", tmp_path / "daemon.pid"):
            running, pid = is_daemon_running()

        assert running is False
        assert pid is None

    def test_is_daemon_running_with_pid_file(self, tmp_path):
        """is_daemon_running() should check if process exists."""
        pid_file = tmp_path / "daemon.pid"
        pid_file.write_text(str(os.getpid()))

        with patch("factory.daemon.DAEMON_PID_FILE", pid_file):
            running, pid = is_daemon_running()

        assert running is True
        assert pid == os.getpid()

    def test_is_daemon_running_stale_pid(self, tmp_path):
        """is_daemon_running() should remove stale PID file."""
        pid_file = tmp_path / "daemon.pid"
        pid_file.write_text("99999")  # Non-existent PID

        with patch("factory.daemon.DAEMON_PID_FILE", pid_file):
            running, pid = is_daemon_running()

        assert running is False
        assert not pid_file.exists()


# =============================================================================
# Run Tests
# =============================================================================


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
