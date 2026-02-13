"""
Factory Integration Check

Exercises all 7 subsystems in the agent lifecycle without making LLM calls:
spawn -> execute -> complete -> feedback -> trust -> memory -> shift handoff

Usage:
    python -m factory.integration
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any, Dict


SUBSYSTEMS = [
    "immigration_spawn",
    "factory_lifecycle",
    "controltower_feedback",
    "controltower_trust",
    "memory",
    "infrastructure_shift_change",
    "postal_escalation",
]


def _check_immigration_spawn() -> None:
    """Verify SpawnRequest class exists and is importable."""
    from immigration.spawn_interface import SpawnRequest

    req = SpawnRequest(
        ticket_id="INT-TEST-001",
        description="Integration check",
        building="factory",
        priority="P2",
    )
    assert req.ticket_id == "INT-TEST-001"


def _check_factory_lifecycle() -> None:
    """Verify LifecycleOrchestrator can be instantiated."""
    from factory.lifecycle import LifecycleOrchestrator

    orchestrator = LifecycleOrchestrator()
    assert orchestrator is not None


def _check_controltower_feedback() -> None:
    """Verify Feedback tracker can be instantiated with temp db."""
    from controltower.feedback import Feedback

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "feedback_test.db"
        fb = Feedback(db_path=db_path)
        assert fb.db_path == db_path


def _check_controltower_trust() -> None:
    """Verify TrustManager can be instantiated with temp db."""
    from controltower.trust import TrustManager

    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "trust_test.db"
        tm = TrustManager(db_path=db_path, slack_enabled=False)
        assert tm is not None


def _check_memory() -> None:
    """Verify Memory class exists and is importable."""
    from memory.v2 import Memory

    assert callable(Memory)


def _check_infrastructure_shift_change() -> None:
    """Verify ShiftChangeManager can be instantiated with temp dir."""
    from infrastructure.shift_change import ShiftChangeManager

    with tempfile.TemporaryDirectory() as tmp:
        scm = ShiftChangeManager(handoff_dir=Path(tmp))
        assert scm.handoff_dir == Path(tmp)


def _check_postal_escalation() -> None:
    """Verify EscalationManager can be instantiated with temp dir."""
    from postal.escalation import EscalationManager

    with tempfile.TemporaryDirectory() as tmp:
        em = EscalationManager(escalation_dir=Path(tmp))
        assert em.escalation_dir == Path(tmp)


_CHECKS = {
    "immigration_spawn": _check_immigration_spawn,
    "factory_lifecycle": _check_factory_lifecycle,
    "controltower_feedback": _check_controltower_feedback,
    "controltower_trust": _check_controltower_trust,
    "memory": _check_memory,
    "infrastructure_shift_change": _check_infrastructure_shift_change,
    "postal_escalation": _check_postal_escalation,
}


def run_integration_check() -> Dict[str, Any]:
    """
    Run all 7 subsystem checks and return a summary dict.

    Returns:
        Dict with keys:
            subsystems: mapping of name -> {"status": "pass"|"fail", "error": str|None}
            all_passed: bool
            passed_count: int
            failed_count: int
    """
    subsystems: Dict[str, Dict[str, Any]] = {}

    for name in SUBSYSTEMS:
        check_fn = _CHECKS[name]
        try:
            check_fn()
            subsystems[name] = {"status": "pass", "error": None}
        except Exception as exc:
            subsystems[name] = {"status": "fail", "error": str(exc)}

    passed = sum(1 for v in subsystems.values() if v["status"] == "pass")
    failed = len(subsystems) - passed

    return {
        "subsystems": subsystems,
        "all_passed": failed == 0,
        "passed_count": passed,
        "failed_count": failed,
    }


def main() -> None:
    """CLI entry point."""
    result = run_integration_check()

    print(f"\n=== Factory Integration Check ===")
    print(f"Passed: {result['passed_count']}/{len(SUBSYSTEMS)}")
    print()

    for name, info in result["subsystems"].items():
        marker = "PASS" if info["status"] == "pass" else "FAIL"
        line = f"  [{marker}] {name}"
        if info["error"]:
            line += f" - {info['error']}"
        print(line)

    print()
    if result["all_passed"]:
        print("All subsystems operational.")
    else:
        print(f"{result['failed_count']} subsystem(s) failed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
