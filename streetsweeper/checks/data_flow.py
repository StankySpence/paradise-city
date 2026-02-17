#!/usr/bin/env python3
"""
Data Flow Health Check - Verify the Completion → Feedback → Trust → Memory chain.

Verifies:
1. Factory lifecycle calls feedback.record_outcome() on completion
2. Trust subscribes to Grid events for feedback updates
3. Memory integration exists in lifecycle
4. Grid pub/sub is functional

Remediation:
- Reports specific data flow breaks
- Cannot auto-fix code wiring (just provides diagnostics)
"""

import time
from pathlib import Path
from typing import Optional

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

# Remediation properties
CAN_REMEDIATE = False  # Cannot auto-fix data flow wiring


def run_check() -> CheckResult:
    """
    Run the data flow connectivity check.

    Verifies the chain: Completion → Feedback → Trust → Memory
    """
    start = time.time()
    issues = []
    details = {
        "completion_to_feedback": False,
        "feedback_records_to_db": False,
        "trust_subscribes_to_grid": False,
        "trust_updates_from_outcomes": False,
        "memory_integration": False,
        "grid_functional": False,
    }

    # Check 1: Lifecycle calls feedback
    try:
        lifecycle_path = Path(__file__).parent.parent.parent / "factory" / "lifecycle.py"
        if lifecycle_path.exists():
            content = lifecycle_path.read_text()
            if "record_outcome" in content or "feedback" in content.lower():
                details["completion_to_feedback"] = True
            else:
                issues.append("Factory lifecycle does not call feedback.record_outcome()")
    except Exception as e:
        issues.append(f"Cannot read factory/lifecycle.py: {e}")

    # Check 2: Feedback module has record_outcome
    try:
        from controltower.feedback import Feedback

        fb = Feedback()
        if hasattr(fb, "record_outcome"):
            details["feedback_records_to_db"] = True
        else:
            issues.append("Feedback class missing record_outcome method")
    except ImportError as e:
        issues.append(f"Cannot import controltower.feedback: {e}")

    # Check 3: Trust subscribes to Grid
    try:
        trust_path = Path(__file__).parent.parent.parent / "controltower" / "trust.py"
        if trust_path.exists():
            content = trust_path.read_text()
            if "subscribe" in content and ("grid" in content.lower() or "Grid" in content):
                details["trust_subscribes_to_grid"] = True
            else:
                issues.append("Trust does not subscribe to Grid events")

            if "update_from_outcome" in content or "record_outcome" in content:
                details["trust_updates_from_outcomes"] = True
            else:
                issues.append("Trust does not update from outcomes")
    except Exception as e:
        issues.append(f"Cannot read controltower/trust.py: {e}")

    # Check 4: Grid is functional
    try:
        from controltower.grid import get_grid

        grid = get_grid()
        if grid is not None:
            details["grid_functional"] = True
        else:
            issues.append("Grid singleton returned None")
    except ImportError as e:
        issues.append(f"Cannot import controltower.grid: {e}")

    # Check 5: Memory integration in lifecycle
    try:
        lifecycle_path = Path(__file__).parent.parent.parent / "factory" / "lifecycle.py"
        if lifecycle_path.exists():
            content = lifecycle_path.read_text()
            if "memory" in content.lower() or "Memory" in content:
                details["memory_integration"] = True
    except Exception:
        pass  # Memory integration is optional

    duration = (time.time() - start) * 1000

    # Count passed checks
    passed = sum(1 for v in details.values() if v)
    total = len(details)

    # Determine status
    if passed == total:
        return CheckResult(
            name="data_flow",
            status=CheckStatus.PASSED,
            message="Data flow chain complete: Completion → Feedback → Trust → Memory",
            details=details,
            duration_ms=duration,
        )
    elif passed >= total - 2:  # Allow 2 missing (e.g., memory is optional)
        return CheckResult(
            name="data_flow",
            status=CheckStatus.WARNING,
            message=f"Data flow partially connected ({passed}/{total}): {'; '.join(issues[:2])}",
            details=details,
            duration_ms=duration,
        )
    else:
        return CheckResult(
            name="data_flow",
            status=CheckStatus.FAILED,
            message=f"Data flow broken ({passed}/{total}): {'; '.join(issues)}",
            details=details,
            duration_ms=duration,
        )


def get_remediation_plan(result: CheckResult) -> Optional[RemediationPlan]:
    """
    Get remediation plan for data flow issues.

    Note: Cannot auto-fix code integration issues - returns diagnostic info only.
    """
    if result.status == CheckStatus.PASSED:
        return None

    actions = []
    details = result.details or {}

    if not details.get("completion_to_feedback"):
        actions.append(
            RemediationAction(
                action_type="manual_fix",
                target="factory/lifecycle.py",
                description="Add feedback.record_outcome() call in record_completion()",
                reversible=True,
                destructive=False,
            )
        )

    if not details.get("trust_subscribes_to_grid"):
        actions.append(
            RemediationAction(
                action_type="manual_fix",
                target="controltower/trust.py",
                description="Add subscribe_to_grid() that listens for factory.ticket.completed events",
                reversible=True,
                destructive=False,
            )
        )

    if not details.get("memory_integration"):
        actions.append(
            RemediationAction(
                action_type="manual_fix",
                target="factory/lifecycle.py",
                description="Add memory.add() call to store learnings from completed tickets",
                reversible=True,
                destructive=False,
            )
        )

    return RemediationPlan(
        check_name="data_flow",
        actions=actions,
        requires_confirmation=True,
        estimated_impact="high",
    )


def execute_remediation(plan: RemediationPlan) -> RemediationResult:
    """
    Execute remediation for data flow.

    Note: Cannot auto-fix - returns instructions for manual fix.
    """
    return RemediationResult(
        plan=plan,
        status=RemediationStatus.NOT_APPLICABLE,
        message="Data flow issues require manual code fixes. See actions for guidance.",
        actions_attempted=0,
        actions_succeeded=0,
        actions_failed=0,
    )
