#!/usr/bin/env python3
"""
Unit tests for Postal building: escalation, approval watcher, channel notifier.

Tests run offline - no Slack token, no SMTP, no external services needed.
"""

import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure project root on path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from postal.escalation import (
    AutoDelegationPolicy,
    ChannelNotifier,
    EscalationChannel,
    EscalationManager,
    EscalationRequest,
    EscalationStatus,
    EscalationUrgency,
)


class TestEscalationRequest:
    """Test EscalationRequest serialization."""

    def _make_request(self, **overrides) -> EscalationRequest:
        now = datetime.now(timezone.utc)
        defaults = dict(
            escalation_id="ESC-TEST-001",
            reason="Budget exceeded",
            urgency=EscalationUrgency.HIGH,
            context={"budget_used": 50},
            source_building="factory",
            source_agent_id="agent-1",
            created_at=now,
            timeout_seconds=120,
            timeout_at=now + timedelta(seconds=120),
        )
        defaults.update(overrides)
        return EscalationRequest(**defaults)

    def test_to_dict_roundtrip(self):
        req = self._make_request()
        d = req.to_dict()
        restored = EscalationRequest.from_dict(d)
        assert restored.escalation_id == req.escalation_id
        assert restored.urgency == req.urgency
        assert restored.reason == req.reason
        assert restored.context == req.context

    def test_default_status_pending(self):
        req = self._make_request()
        assert req.status == EscalationStatus.PENDING

    def test_auto_delegation_policy_default(self):
        req = self._make_request()
        assert req.auto_delegation_policy == AutoDelegationPolicy.RETRY_ESCALATION


class TestChannelNotifier:
    """Test individual notification channels."""

    def test_stdout_notification(self, capsys):
        notifier = ChannelNotifier()
        now = datetime.now(timezone.utc)
        req = EscalationRequest(
            escalation_id="ESC-STDOUT-001",
            reason="Test stdout",
            urgency=EscalationUrgency.NORMAL,
            context={},
            source_building="testtrack",
            source_agent_id=None,
            created_at=now,
            timeout_seconds=300,
            timeout_at=now + timedelta(seconds=300),
        )
        result = notifier.notify(EscalationChannel.STDOUT, req, {})
        assert result is True
        captured = capsys.readouterr()
        assert "ESC-STDOUT-001" in captured.out

    def test_log_file_notification(self):
        notifier = ChannelNotifier()
        now = datetime.now(timezone.utc)
        req = EscalationRequest(
            escalation_id="ESC-LOG-001",
            reason="Test log",
            urgency=EscalationUrgency.LOW,
            context={},
            source_building="testtrack",
            source_agent_id=None,
            created_at=now,
            timeout_seconds=900,
            timeout_at=now + timedelta(seconds=900),
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "test.log"
            result = notifier.notify(
                EscalationChannel.LOG_FILE, req, {"log_path": str(log_path)}
            )
            assert result is True
            content = log_path.read_text()
            assert "ESC-LOG-001" in content
            assert "LOW" in content

    def test_email_unconfigured_returns_false(self):
        notifier = ChannelNotifier()
        now = datetime.now(timezone.utc)
        req = EscalationRequest(
            escalation_id="ESC-EMAIL-001",
            reason="Test email",
            urgency=EscalationUrgency.NORMAL,
            context={},
            source_building="testtrack",
            source_agent_id=None,
            created_at=now,
            timeout_seconds=300,
            timeout_at=now + timedelta(seconds=300),
        )
        # No SMTP config = should return False gracefully
        result = notifier.notify(EscalationChannel.EMAIL, req, {})
        assert result is False


class TestEscalationManager:
    """Test EscalationManager lifecycle."""

    def _make_manager(self, tmpdir: str) -> EscalationManager:
        manager = EscalationManager(escalation_dir=Path(tmpdir))
        # Disable all channels except stdout for testing
        for ch in manager._channels:
            ch.enabled = False
        return manager

    def test_escalate_creates_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            req = mgr.escalate(
                reason="Test escalation",
                urgency="normal",
                source_building="testtrack",
            )
            assert req.escalation_id.startswith("ESC-")
            assert req.status == EscalationStatus.PENDING
            # File should exist on disk
            files = list(Path(tmpdir).glob("ESC-*.json"))
            assert len(files) == 1

    def test_respond_resolves(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            req = mgr.escalate(reason="Need approval", urgency="high", source_building="factory")
            ok = mgr.respond(req.escalation_id, {"action": "approved"}, responder="dru")
            assert ok is True
            loaded = mgr._load_request(req.escalation_id)
            assert loaded.status == EscalationStatus.RESOLVED
            assert loaded.responder == "dru"

    def test_timeout_detection(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            req = mgr.escalate(
                reason="Urgent",
                urgency="critical",
                source_building="factory",
                timeout_override=0,  # Immediate timeout
            )
            # Manually set timeout_at in the past
            req.timeout_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            mgr._save_request(req)
            assert mgr.is_timed_out(req.escalation_id) is True

    def test_auto_approve_policy(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            req = mgr.escalate(
                reason="Auto test",
                urgency="low",
                source_building="testtrack",
                auto_delegation_policy="auto_approve",
                timeout_override=0,
            )
            req.timeout_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            mgr._save_request(req)
            result = mgr.auto_delegate(req.escalation_id)
            assert result is not None
            assert result["action"] == "approved"
            loaded = mgr._load_request(req.escalation_id)
            assert loaded.status == EscalationStatus.AUTO_DELEGATED

    def test_get_pending(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            mgr.escalate(reason="A", urgency="low", source_building="a")
            mgr.escalate(reason="B", urgency="critical", source_building="b")
            mgr.escalate(reason="C", urgency="normal", source_building="c")
            pending = mgr.get_pending()
            assert len(pending) == 3
            # Critical should be first
            assert pending[0].urgency == EscalationUrgency.CRITICAL

    def test_stats(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = self._make_manager(tmpdir)
            req = mgr.escalate(reason="Stats test", urgency="normal", source_building="test")
            mgr.respond(req.escalation_id, {"action": "ok"})
            stats = mgr.get_stats()
            assert stats["resolved"] >= 1


class TestApprovalWatcher:
    """Test ApprovalWatcher without Slack API."""

    def _make_watcher(self, tmpdir):
        from postal.approval_watcher import ApprovalWatcher
        watcher = ApprovalWatcher.__new__(ApprovalWatcher)
        watcher.logger = MagicMock()
        watcher.token = None  # enabled is a @property backed by token
        watcher._client = None
        watcher._pending = {}
        watcher.storage_path = Path(tmpdir) / "pending.json"
        return watcher

    def test_track_approval(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            watcher = self._make_watcher(tmpdir)

            approval = watcher.track_approval(
                message_ts="1234567890.123",
                channel="C123",
                escalation_id="ESC-TRACK-001",
                timeout_minutes=30,
                context={"test": True},
            )
            assert approval.escalation_id == "ESC-TRACK-001"
            assert approval.channel == "C123"
            assert len(watcher._pending) == 1

    def test_cancel_approval(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            watcher = self._make_watcher(tmpdir)

            watcher.track_approval(
                message_ts="ts1", channel="C1", escalation_id="ESC-001"
            )
            assert watcher.cancel_approval("ESC-001") is True
            assert len(watcher._pending) == 0
            assert watcher.cancel_approval("ESC-999") is False

    def test_status(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            watcher = self._make_watcher(tmpdir)

            status = watcher.status()
            assert status["enabled"] is False
            assert status["pending_count"] == 0


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
