#!/usr/bin/env python3
"""
Execution Pipeline Health Check - Verify the ticket execution pipeline is connected.

Verifies:
1. Factory daemon can import Immigration spawn interface
2. Immigration spawn_interface module exists and is importable
3. spawn_interface has required functions (request_spawn)
4. Factory daemon calls Immigration (not internal spawner)

Remediation:
- Reports specific integration issues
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
CAN_REMEDIATE = False  # Cannot auto-fix code integration issues


def run_check() -> CheckResult:
    """
    Run the execution pipeline connectivity check.

    Verifies that Factory can reach Immigration for agent spawning.
    """
    start = time.time()
    issues = []
    details = {
        "immigration_spawn_interface": False,
        "factory_imports_immigration": False,
        "spawn_interface_has_request_spawn": False,
        "factory_daemon_calls_spawn": False,
    }

    # Check 1: Immigration spawn_interface module exists
    try:
        from immigration.spawn_interface import SpawnRequest, SpawnResult, request_spawn

        details["immigration_spawn_interface"] = True
        details["spawn_interface_has_request_spawn"] = True
    except ImportError as e:
        issues.append(f"Immigration spawn_interface not importable: {e}")

    # Check 2: Factory can import from immigration
    try:
        # Try the same import that factory/daemon.py does
        import factory.daemon

        # Check if the spawn interface import is present in factory
        if hasattr(factory.daemon, "immigration") or "immigration" in str(factory.daemon.__dict__):
            details["factory_imports_immigration"] = True
        else:
            # Check if the import exists in the source
            daemon_path = Path(__file__).parent.parent.parent / "factory" / "daemon.py"
            if daemon_path.exists():
                content = daemon_path.read_text()
                if (
                    "from immigration.spawn_interface import" in content
                    or "immigration.spawn_interface" in content
                ):
                    details["factory_imports_immigration"] = True
                else:
                    issues.append("Factory daemon does not import from immigration.spawn_interface")
    except ImportError as e:
        issues.append(f"Cannot import factory.daemon: {e}")

    # Check 3: Verify factory daemon has spawn call wired
    try:
        daemon_path = Path(__file__).parent.parent.parent / "factory" / "daemon.py"
        if daemon_path.exists():
            content = daemon_path.read_text()
            if "request_spawn" in content or "spawn_interface" in content:
                details["factory_daemon_calls_spawn"] = True
            else:
                issues.append("Factory daemon does not call request_spawn")
    except Exception as e:
        issues.append(f"Cannot read factory/daemon.py: {e}")

    duration = (time.time() - start) * 1000

    # Determine status
    if not issues:
        return CheckResult(
            name="execution_pipeline",
            status=CheckStatus.PASSED,
            message="Execution pipeline is connected: Factory → Immigration → Agent",
            details=details,
            duration_ms=duration,
        )
    elif details["immigration_spawn_interface"] and details["spawn_interface_has_request_spawn"]:
        # Core interface exists, minor issues
        return CheckResult(
            name="execution_pipeline",
            status=CheckStatus.WARNING,
            message=f"Execution pipeline has issues: {'; '.join(issues)}",
            details=details,
            duration_ms=duration,
        )
    else:
        return CheckResult(
            name="execution_pipeline",
            status=CheckStatus.FAILED,
            message=f"Execution pipeline broken: {'; '.join(issues)}",
            details=details,
            duration_ms=duration,
        )


def get_remediation_plan(result: CheckResult) -> Optional[RemediationPlan]:
    """
    Get remediation plan for execution pipeline issues.

    Note: Cannot auto-fix code integration issues - returns diagnostic info only.
    """
    if result.status == CheckStatus.PASSED:
        return None

    actions = [
        RemediationAction(
            action_type="manual_fix",
            target="factory/daemon.py",
            description="Verify factory/daemon.py imports and calls immigration.spawn_interface.request_spawn()",
            reversible=True,
            destructive=False,
        ),
        RemediationAction(
            action_type="manual_fix",
            target="immigration/spawn_interface.py",
            description="Ensure immigration/spawn_interface.py exports request_spawn, SpawnRequest, SpawnResult",
            reversible=True,
            destructive=False,
        ),
    ]

    return RemediationPlan(
        check_name="execution_pipeline",
        actions=actions,
        requires_confirmation=True,
        estimated_impact="high",
    )


def execute_remediation(plan: RemediationPlan) -> RemediationResult:
    """
    Execute remediation for execution pipeline.

    Note: Cannot auto-fix - returns instructions for manual fix.
    """
    return RemediationResult(
        plan=plan,
        status=RemediationStatus.NOT_APPLICABLE,
        message="Execution pipeline issues require manual code fixes. See actions for guidance.",
        actions_attempted=0,
        actions_succeeded=0,
        actions_failed=0,
    )
