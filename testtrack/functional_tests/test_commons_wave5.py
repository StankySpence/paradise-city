"""
Wave 5: Commons Part 2 - Postal, Infrastructure, Street Sweeper Tests
"""

from __future__ import annotations

import tempfile
from pathlib import Path

# === Postal Per-Building Slack Channels ===


def test_postal_get_channel_for_building():
    """get_channel_for_building returns a channel string."""
    from postal.slack_bots import get_channel_for_building

    channel = get_channel_for_building("factory")
    assert isinstance(channel, str)
    assert len(channel) > 0


def test_postal_get_channel_config():
    """get_channel_config returns building->channel mapping."""
    from postal.slack_bots import get_channel_config

    config = get_channel_config()
    assert isinstance(config, dict)
    assert len(config) > 0


# === Postal Escalation Chain ===


def test_postal_escalation_manager_instantiates():
    """EscalationManager can be created with new chain methods."""
    from postal.escalation import EscalationManager

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = EscalationManager(escalation_dir=Path(tmpdir))
        assert manager is not None
        assert hasattr(manager, "escalate")
        assert hasattr(manager, "escalate_with_chain")
        assert hasattr(manager, "get_chain_stats")


def test_postal_escalation_chain_build():
    """_build_escalation_chain returns ordered list."""
    from postal.escalation import EscalationManager

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = EscalationManager(escalation_dir=Path(tmpdir))
        chain = manager._build_escalation_chain("normal")
        assert isinstance(chain, list)
        assert len(chain) > 0


def test_postal_escalation_chain_stats():
    """get_chain_stats returns dict."""
    from postal.escalation import EscalationManager

    with tempfile.TemporaryDirectory() as tmpdir:
        manager = EscalationManager(escalation_dir=Path(tmpdir))
        stats = manager.get_chain_stats()
        assert isinstance(stats, dict)


# === Postal Approval Templates ===


def test_postal_approval_watcher_instantiates():
    """ApprovalWatcher has new template methods."""
    from postal.approval_watcher import ApprovalWatcher

    watcher = ApprovalWatcher()
    assert watcher is not None
    assert hasattr(watcher, "_format_approval_message")
    assert hasattr(watcher, "get_pending_approvals_summary")
    assert hasattr(watcher, "bulk_approve")


def test_postal_approval_format_message():
    """_format_approval_message returns string."""
    from postal.approval_watcher import ApprovalWatcher

    watcher = ApprovalWatcher()
    msg = watcher._format_approval_message(
        {"reason": "test", "urgency": "normal"},
        template="default",
    )
    assert isinstance(msg, str)
    assert len(msg) > 0


# === Infrastructure Dispatch Board ===


def test_dispatch_board_instantiates():
    """DispatchBoard has new methods."""
    from infrastructure.dispatch import DispatchBoard

    board = DispatchBoard()
    assert board is not None
    assert hasattr(board, "get_board_state")
    assert hasattr(board, "assign_next")
    assert hasattr(board, "get_bottlenecks")


def test_dispatch_board_state():
    """get_board_state returns dict."""
    from infrastructure.dispatch import DispatchBoard

    board = DispatchBoard()
    state = board.get_board_state()
    assert isinstance(state, dict)


def test_dispatch_board_bottlenecks():
    """get_bottlenecks returns list."""
    from infrastructure.dispatch import DispatchBoard

    board = DispatchBoard()
    bottlenecks = board.get_bottlenecks()
    assert isinstance(bottlenecks, list)


# === Infrastructure Briefing Templates ===


def test_briefing_assembler_instantiates():
    """BriefingAssembler has template methods."""
    from infrastructure.briefing import BriefingAssembler

    assembler = BriefingAssembler()
    assert assembler is not None
    assert hasattr(assembler, "get_template")
    assert hasattr(assembler, "render_briefing")
    assert hasattr(assembler, "assemble")


def test_briefing_get_template():
    """get_template returns dict for a building."""
    from infrastructure.briefing import BriefingAssembler

    assembler = BriefingAssembler()
    template = assembler.get_template("factory")
    assert isinstance(template, dict)


# === Infrastructure Shift Change ===


def test_shift_change_manager_instantiates():
    """ShiftChangeManager has handoff methods."""
    from infrastructure.shift_change import ShiftChangeManager

    manager = ShiftChangeManager()
    assert manager is not None
    assert hasattr(manager, "create_handoff")
    assert hasattr(manager, "receive_handoff")
    assert hasattr(manager, "get_recent_handoffs")


def test_shift_change_create_handoff():
    """create_handoff returns dict."""
    from infrastructure.shift_change import ShiftChangeManager

    manager = ShiftChangeManager()
    handoff = manager.create_handoff(
        outgoing_agent_id="test-agent-001",
        building="factory",
    )
    assert isinstance(handoff, dict)


def test_shift_change_get_recent():
    """get_recent_handoffs returns list."""
    from infrastructure.shift_change import ShiftChangeManager

    manager = ShiftChangeManager()
    recent = manager.get_recent_handoffs("factory", count=5)
    assert isinstance(recent, list)


# === Street Sweeper Deep Checks ===


def test_deep_checks_run():
    """run_deep_analysis returns dict."""
    from streetsweeper.checks.deep import run_deep_analysis

    results = run_deep_analysis()
    assert isinstance(results, dict)


def test_deep_checks_individual():
    """Individual deep check functions exist."""
    from streetsweeper.checks.deep import (
        check_circular_imports,
        check_credential_leaks,
        check_dead_code,
        check_deprecated_apis,
    )

    for check_fn in [
        check_circular_imports,
        check_credential_leaks,
        check_dead_code,
        check_deprecated_apis,
    ]:
        result = check_fn()
        assert result is not None
        assert hasattr(result, "status")


# === Street Sweeper Auto-Remediation ===


def test_auto_remediator_instantiates():
    """AutoRemediator can be created."""
    from streetsweeper.remediation import AutoRemediator

    remediator = AutoRemediator()
    assert remediator is not None
    assert hasattr(remediator, "get_fixable_issues")
    assert hasattr(remediator, "apply_fixes")
    assert hasattr(remediator, "rollback_fixes")


def test_auto_remediator_scan():
    """get_fixable_issues finds missing future annotations."""
    from streetsweeper.remediation import AutoRemediator

    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test_module.py"
        test_file.write_text("def hello():\n    return 1\n")

        remediator = AutoRemediator(root=tmpdir)
        issues = remediator.get_fixable_issues(tmpdir)
        assert isinstance(issues, list)
        assert len(issues) >= 1


def test_auto_remediator_dry_run():
    """apply_fixes dry_run doesn't modify files."""
    from streetsweeper.remediation import AutoRemediator

    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test_module.py"
        original = "def hello():\n    return 1\n"
        test_file.write_text(original)

        remediator = AutoRemediator(root=tmpdir)
        issues = remediator.get_fixable_issues(tmpdir)
        result = remediator.apply_fixes(issues, dry_run=True)

        assert isinstance(result, dict)
        assert result["dry_run"] is True
        assert test_file.read_text() == original
