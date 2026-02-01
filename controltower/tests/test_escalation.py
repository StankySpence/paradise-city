#!/usr/bin/env python3
"""
Unit tests for Control Tower Escalation Engine

Tests escalation logic moved from Factory to Control Tower.
"""

import json
import pytest
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from escalation import (
    EscalationEngine,
    EscalationType,
    EscalationAction,
    EscalationRule,
    Escalation,
)


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def temp_dirs(tmp_path):
    """Create temporary directories for testing."""
    controltower_root = tmp_path / "controltower"
    controltower_root.mkdir(parents=True, exist_ok=True)
    
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    
    factory_root = tmp_path / "factory"
    factory_root.mkdir(parents=True, exist_ok=True)
    
    return {
        "controltower_root": controltower_root,
        "config_dir": config_dir,
        "factory_root": factory_root,
    }


@pytest.fixture
def test_config(temp_dirs):
    """Create test escalation configuration."""
    config = {
        "rules": [
            {
                "trigger": "time_exceeded",
                "threshold": 10,
                "action": "spawn_helper",
                "params": {"helper_type": "worker"}
            },
            {
                "trigger": "cost_exceeded",
                "threshold": 0.50,
                "action": "escalate_human",
                "params": {"reason": "cost_overrun"}
            },
            {
                "trigger": "turns_exceeded",
                "threshold": 20,
                "action": "reassign",
                "params": {"prefer_station": "dispatcher"}
            },
            {
                "trigger": "retries_exceeded",
                "threshold": 3,
                "action": "abort",
                "params": {"notify_human": True}
            }
        ],
        "defaults": {},
        "action_configs": {
            "spawn_helper": {
                "max_helpers_per_ticket": 2,
                "helper_timeout_minutes": 5
            },
            "reassign": {
                "fallback_station": "dispatcher",
                "preserve_progress": True
            },
            "escalate_human": {
                "auto_pause_ticket": True
            },
            "abort": {
                "archive_artifacts": True,
                "create_postmortem": True
            }
        }
    }
    
    config_path = temp_dirs["config_dir"] / "escalation.json"
    config_path.write_text(json.dumps(config, indent=2))
    
    return config


@pytest.fixture
def engine(temp_dirs, test_config):
    """Create escalation engine with test configuration."""
    # Patch the module-level constants before creating the engine
    import escalation
    escalation.CONTROLTOWER_ROOT = temp_dirs["controltower_root"]
    escalation.CONFIG_DIR = temp_dirs["config_dir"]
    escalation.FACTORY_ROOT = temp_dirs["factory_root"]
    escalation.ESCALATION_LOG = temp_dirs["controltower_root"] / "escalation.jsonl"
    escalation.ESCALATIONS_DIR = temp_dirs["controltower_root"] / "escalations"
    
    return EscalationEngine()


@pytest.fixture
def sample_ticket():
    """Create a sample ticket for testing."""
    return {
        "id": "TEST-001",
        "description": "Test ticket",
        "station": "builder",
        "status": "active",
        "started_at": datetime.now().isoformat(),
        "turns": 5,
        "cost": 0.10,
        "retries": 0,
    }


# ─────────────────────────────────────────────────────────────────────────────
# RULE LOADING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_load_rules_from_config(engine):
    """Test that rules are loaded from configuration."""
    assert len(engine.rules) > 0
    assert any(rule.trigger == "time_exceeded" for rule in engine.rules)
    assert any(rule.trigger == "cost_exceeded" for rule in engine.rules)


def test_rule_properties(engine):
    """Test escalation rule properties."""
    rule = engine._get_rule_by_trigger("time_exceeded")
    assert rule is not None
    assert rule.threshold == 10
    assert rule.action == EscalationAction.SPAWN_HELPER


def test_get_rules_summary(engine):
    """Test getting rules summary."""
    summary = engine.get_rules_summary()
    assert len(summary) > 0
    assert all("trigger" in rule for rule in summary)
    assert all("threshold" in rule for rule in summary)
    assert all("action" in rule for rule in summary)


# ─────────────────────────────────────────────────────────────────────────────
# TIME THRESHOLD TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_time_exceeded_detection(engine, sample_ticket):
    """Test detection of time threshold violation."""
    # Set started_at to 15 minutes ago (exceeds 10 min threshold)
    sample_ticket["started_at"] = (datetime.now() - timedelta(minutes=15)).isoformat()
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.TIME_EXCEEDED for e in escalations)


def test_time_not_exceeded(engine, sample_ticket):
    """Test no escalation when time threshold not exceeded."""
    # Set started_at to 5 minutes ago (under 10 min threshold)
    sample_ticket["started_at"] = (datetime.now() - timedelta(minutes=5)).isoformat()
    
    escalations = engine.check_ticket(sample_ticket)
    
    # Should not have time escalation
    assert not any(e.escalation_type == EscalationType.TIME_EXCEEDED for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# COST THRESHOLD TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_cost_exceeded_detection(engine, sample_ticket):
    """Test detection of cost threshold violation."""
    sample_ticket["cost"] = 0.75  # Exceeds 0.50 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.COST_EXCEEDED for e in escalations)


def test_cost_not_exceeded(engine, sample_ticket):
    """Test no escalation when cost threshold not exceeded."""
    sample_ticket["cost"] = 0.25  # Under 0.50 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert not any(e.escalation_type == EscalationType.COST_EXCEEDED for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# TURNS THRESHOLD TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_turns_exceeded_detection(engine, sample_ticket):
    """Test detection of turns threshold violation."""
    sample_ticket["turns"] = 25  # Exceeds 20 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.TURNS_EXCEEDED for e in escalations)


def test_turns_not_exceeded(engine, sample_ticket):
    """Test no escalation when turns threshold not exceeded."""
    sample_ticket["turns"] = 15  # Under 20 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert not any(e.escalation_type == EscalationType.TURNS_EXCEEDED for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# RETRIES THRESHOLD TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_retries_exceeded_detection(engine, sample_ticket):
    """Test detection of retries threshold violation."""
    sample_ticket["retries"] = 5  # Exceeds 3 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.RETRIES_EXCEEDED for e in escalations)


def test_retries_not_exceeded(engine, sample_ticket):
    """Test no escalation when retries threshold not exceeded."""
    sample_ticket["retries"] = 2  # Under 3 threshold
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert not any(e.escalation_type == EscalationType.RETRIES_EXCEEDED for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# BLOCKED THRESHOLD TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_blocked_too_long_detection(sample_ticket, temp_dirs):
    """Test detection of blocked threshold violation."""
    # Create thresholds.json with blocked threshold
    thresholds = {
        "escalation": {
            "blocked_to_expeditor_minutes": 3
        }
    }
    thresholds_path = temp_dirs["config_dir"] / "thresholds.json"
    thresholds_path.write_text(json.dumps(thresholds))
    
    # Create engine after writing thresholds
    import escalation
    escalation.CONTROLTOWER_ROOT = temp_dirs["controltower_root"]
    escalation.CONFIG_DIR = temp_dirs["config_dir"]
    escalation.FACTORY_ROOT = temp_dirs["factory_root"]
    escalation.ESCALATION_LOG = temp_dirs["controltower_root"] / "escalation.jsonl"
    escalation.ESCALATIONS_DIR = temp_dirs["controltower_root"] / "escalations"
    
    engine = EscalationEngine()
    
    # Set blocked_at to 5 minutes ago (exceeds 3 min threshold)
    sample_ticket["blocked_at"] = (datetime.now() - timedelta(minutes=5)).isoformat()
    
    escalations = engine.check_ticket(sample_ticket)
    
    assert len(escalations) > 0
    assert any(e.escalation_type == EscalationType.BLOCKED_TOO_LONG for e in escalations)


# ─────────────────────────────────────────────────────────────────────────────
# ESCALATION ACTION TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_execute_notify_action(engine, sample_ticket, temp_dirs):
    """Test execution of notify action."""
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.NOTIFY,
        {"message": "Test notification", "level": "warn"}
    )
    
    assert escalation.action == EscalationAction.NOTIFY
    assert "Notified" in escalation.violation_details
    
    # Check notification log was created
    log_path = temp_dirs["controltower_root"] / "escalations" / "notifications.log"
    assert log_path.exists()


def test_execute_spawn_helper_action(engine, sample_ticket, temp_dirs):
    """Test execution of spawn helper action."""
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.SPAWN_HELPER,
        {"helper_type": "worker"}
    )
    
    assert escalation.action == EscalationAction.SPAWN_HELPER
    
    # Check helper request was created
    helper_dir = temp_dirs["controltower_root"] / "escalations" / "helper_requests"
    assert helper_dir.exists()
    assert len(list(helper_dir.glob("*.json"))) > 0


def test_execute_reassign_action(engine, sample_ticket, temp_dirs):
    """Test execution of reassign action."""
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.REASSIGN,
        {"prefer_station": "dispatcher"}
    )
    
    assert escalation.action == EscalationAction.REASSIGN
    
    # Check reassign request was created
    reassign_dir = temp_dirs["controltower_root"] / "escalations" / "reassign_requests"
    assert reassign_dir.exists()
    assert len(list(reassign_dir.glob("*.json"))) > 0


def test_execute_escalate_human_action(engine, sample_ticket, temp_dirs):
    """Test execution of escalate human action."""
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.ESCALATE_HUMAN,
        {"reason": "threshold_violation", "severity": "high"}
    )
    
    assert escalation.action == EscalationAction.ESCALATE_HUMAN
    
    # Check human review request was created
    review_dir = temp_dirs["controltower_root"] / "escalations" / "human_review"
    assert review_dir.exists()
    assert len(list(review_dir.glob("*.json"))) > 0


def test_execute_abort_action(engine, sample_ticket, temp_dirs):
    """Test execution of abort action."""
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.ABORT,
        {"reason": "threshold_violation"}
    )
    
    assert escalation.action == EscalationAction.ABORT
    
    # Check abort request was created
    abort_dir = temp_dirs["controltower_root"] / "escalations" / "abort_requests"
    assert abort_dir.exists()
    assert len(list(abort_dir.glob("*.json"))) > 0


# ─────────────────────────────────────────────────────────────────────────────
# CONTROL TOWER SPECIFIC TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_escalate_to_system(engine, temp_dirs):
    """Test escalating an issue to system level."""
    issue = {
        "ticket_id": "TEST-001",
        "source": "factory",
        "issue_type": "threshold_violation",
        "severity": "high",
        "description": "Factory ticket exceeded time threshold",
        "context": {"elapsed_minutes": 15}
    }
    
    escalation = engine.escalate_to_system(issue)
    
    assert escalation.ticket_id == "TEST-001"
    assert escalation.station == "factory"
    assert "HIGH" in escalation.violation_details
    
    # Check system escalation file was created
    system_dir = temp_dirs["controltower_root"] / "escalations" / "system"
    assert system_dir.exists()
    assert len(list(system_dir.glob("*.json"))) > 0


def test_handle_factory_escalation(engine, sample_ticket):
    """Test handling escalation from Factory."""
    # Set up ticket to trigger escalation
    sample_ticket["cost"] = 0.75  # Exceeds threshold
    
    escalation = engine.handle_factory_escalation(sample_ticket, "cost_exceeded")
    
    assert escalation is not None
    assert escalation.ticket_id == "TEST-001"


def test_check_factory_tickets(engine, temp_dirs):
    """Test checking Factory tickets for escalations."""
    # Create mock Factory tickets directory
    tickets_dir = temp_dirs["factory_root"] / "tickets" / "active"
    tickets_dir.mkdir(parents=True, exist_ok=True)
    
    # Create a ticket that exceeds threshold
    ticket = {
        "id": "FACTORY-001",
        "started_at": (datetime.now() - timedelta(minutes=15)).isoformat(),
        "cost": 0.10,
        "turns": 5,
        "retries": 0,
        "station": "builder"
    }
    (tickets_dir / "FACTORY-001.json").write_text(json.dumps(ticket))
    
    escalations = engine.check_factory_tickets()
    
    # Should find the time exceeded escalation
    assert len(escalations) > 0


# ─────────────────────────────────────────────────────────────────────────────
# COOLDOWN TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_cooldown_prevents_duplicate_escalation(engine, sample_ticket):
    """Test that cooldown prevents duplicate escalations."""
    sample_ticket["cost"] = 0.75  # Exceeds threshold
    
    # First check should trigger escalation
    escalations1 = engine.check_ticket(sample_ticket)
    assert len(escalations1) > 0
    
    # Second check immediately after should not trigger (cooldown)
    escalations2 = engine.check_ticket(sample_ticket)
    assert len(escalations2) == 0


# ─────────────────────────────────────────────────────────────────────────────
# SPECIAL ESCALATION TYPES
# ─────────────────────────────────────────────────────────────────────────────

def test_check_deadlock(engine):
    """Test deadlock escalation."""
    cycle = ("TICKET-A", "TICKET-B")
    escalation = engine.check_deadlock(cycle)
    
    assert escalation.escalation_type == EscalationType.DEADLOCK
    assert "TICKET-A" in escalation.violation_details
    assert "TICKET-B" in escalation.violation_details


def test_check_stale_worker(engine):
    """Test stale worker escalation."""
    escalation = engine.check_stale_worker("WORKER-001", "TICKET-001", 300.0)
    
    assert escalation.escalation_type == EscalationType.STALE_WORKER
    assert "WORKER-001" in escalation.violation_details
    assert "300" in escalation.violation_details


def test_check_pass_timeout(engine):
    """Test pass timeout escalation."""
    escalation = engine.check_pass_timeout("PASS-001", "builder", "ingredient")
    
    assert escalation.escalation_type == EscalationType.PASS_TIMEOUT
    assert "PASS-001" in escalation.violation_details
    assert "builder" in escalation.violation_details


# ─────────────────────────────────────────────────────────────────────────────
# HISTORY AND LOGGING TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_escalation_logged(engine, sample_ticket, temp_dirs):
    """Test that escalations are logged."""
    sample_ticket["cost"] = 0.75  # Trigger escalation
    
    escalations = engine.check_ticket(sample_ticket)
    assert len(escalations) > 0
    
    # Check log file exists
    log_path = temp_dirs["controltower_root"] / "escalation.jsonl"
    assert log_path.exists()
    
    # Check log contains escalation
    log_content = log_path.read_text()
    assert "TEST-001" in log_content


def test_get_recent_escalations(engine, sample_ticket):
    """Test getting recent escalations."""
    sample_ticket["cost"] = 0.75  # Trigger escalation
    engine.check_ticket(sample_ticket)
    
    recent = engine.get_recent_escalations(hours=24)
    assert len(recent) > 0
    assert any(e["ticket_id"] == "TEST-001" for e in recent)


def test_history(engine, sample_ticket):
    """Test escalation history."""
    sample_ticket["cost"] = 0.75  # Trigger escalation
    engine.check_ticket(sample_ticket)
    
    history = engine.history(limit=10)
    assert len(history) > 0


# ─────────────────────────────────────────────────────────────────────────────
# EDGE CASES
# ─────────────────────────────────────────────────────────────────────────────

def test_multiple_violations(engine, sample_ticket):
    """Test ticket with multiple threshold violations."""
    sample_ticket["started_at"] = (datetime.now() - timedelta(minutes=15)).isoformat()
    sample_ticket["cost"] = 0.75
    sample_ticket["turns"] = 25
    
    escalations = engine.check_ticket(sample_ticket)
    
    # Should have multiple escalations
    assert len(escalations) >= 2


def test_missing_ticket_fields(engine):
    """Test handling ticket with missing fields."""
    incomplete_ticket = {"id": "TEST-002"}
    
    # Should not crash
    escalations = engine.check_ticket(incomplete_ticket)
    assert isinstance(escalations, list)


def test_invalid_timestamp(engine, sample_ticket):
    """Test handling invalid timestamp."""
    sample_ticket["started_at"] = "invalid-timestamp"
    
    # Should not crash
    try:
        escalations = engine.check_ticket(sample_ticket)
    except ValueError:
        # Expected for invalid timestamp
        pass


# ─────────────────────────────────────────────────────────────────────────────
# HELPER LIMIT TESTS
# ─────────────────────────────────────────────────────────────────────────────

def test_max_helpers_limit(engine, sample_ticket, temp_dirs):
    """Test that max helpers limit is enforced."""
    # Create 2 existing helper requests
    helper_dir = temp_dirs["controltower_root"] / "escalations" / "helper_requests"
    helper_dir.mkdir(parents=True, exist_ok=True)
    
    for i in range(2):
        helper_request = {
            "ticket_id": "TEST-001",
            "helper_type": "worker"
        }
        (helper_dir / f"ESC-helper-{i}.json").write_text(json.dumps(helper_request))
    
    # Try to spawn another helper (should be blocked)
    escalation = engine.execute_action(
        sample_ticket,
        EscalationAction.SPAWN_HELPER,
        {"helper_type": "worker"}
    )
    
    assert "Max helpers" in escalation.violation_details


# ─────────────────────────────────────────────────────────────────────────────
# RUN TESTS
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
