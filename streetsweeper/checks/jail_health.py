"""
Street Sweeper Check: Jail Health

Verifies jail containers are functioning if configured.
Returns a passing result when no jail containers are configured.

History:
- Originally checked OpenClaw Mayor container + Suggestions API
- OpenClaw separated as independent research agent (2026-02-20)
- Now gracefully passes when no jail containers exist

Remediation:
- Restarts stale jail containers (if any configured)
- Clears orphaned processes
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from ..sweeper import CheckResult as SweeperCheckResult
    from ..sweeper import CheckStatus
except ImportError:
    # Fallback for standalone execution
    SweeperCheckResult = None
    CheckStatus = None

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)


# Remediation properties
CAN_REMEDIATE = True

# Jail containers to monitor (empty after OpenClaw separation)
JAIL_CONTAINERS: list[str] = []


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_jail_health() -> list[CheckResult]:
    """
    Run all Jail health checks.

    Returns passing results when no jail containers are configured.
    """
    results = []

    if not JAIL_CONTAINERS:
        results.append(
            CheckResult(
                name="jail.container",
                status="pass",
                message="No jail containers configured",
            )
        )
        return results

    # Check each configured container
    for container_name in JAIL_CONTAINERS:
        try:
            result = subprocess.run(
                ["docker", "inspect", container_name, "--format", "{{.State.Status}}"],
                capture_output=True,
                text=True,
            )
            container_status = result.stdout.strip()

            if container_status == "running":
                results.append(
                    CheckResult(
                        name=f"jail.container.{container_name}",
                        status="pass",
                        message=f"{container_name} running",
                    )
                )
            elif container_status:
                results.append(
                    CheckResult(
                        name=f"jail.container.{container_name}",
                        status="warn",
                        message=f"{container_name} status: {container_status}",
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name=f"jail.container.{container_name}",
                        status="fail",
                        message=f"{container_name} not found",
                    )
                )
        except Exception as e:
            results.append(
                CheckResult(
                    name=f"jail.container.{container_name}",
                    status="fail",
                    message=f"Docker check failed for {container_name}: {e}",
                )
            )

    return results


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for jail health issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="jail_health",
        requires_confirmation=True,
        estimated_impact="medium",
    )

    if not JAIL_CONTAINERS:
        return plan

    for container_name in JAIL_CONTAINERS:
        try:
            result = subprocess.run(
                ["docker", "inspect", container_name, "--format", "{{.State.Status}}"],
                capture_output=True,
                text=True,
            )
            container_status = result.stdout.strip()

            if container_status and container_status != "running":
                plan.actions.append(
                    RemediationAction(
                        action_type="restart_jail_container",
                        target=container_name,
                        description=f"Restart jail container (current status: {container_status})",
                        reversible=True,
                        destructive=False,
                    )
                )
            elif not container_status:
                plan.actions.append(
                    RemediationAction(
                        action_type="start_jail_container",
                        target=container_name,
                        description=f"Start missing jail container: {container_name}",
                        reversible=True,
                        destructive=False,
                    )
                )
        except Exception:
            pass

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for jail health issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="jail_health",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No jail health issues to fix",
        )

    if dry_run:
        return RemediationResult(
            check_name="jail_health",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would perform {len(plan.actions)} action(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details: dict = {"actions": []}

    for action in plan.actions:
        try:
            if action.action_type == "restart_jail_container":
                result = subprocess.run(
                    ["docker", "restart", action.target],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    details["actions"].append(
                        {"action": action.to_dict(), "result": "restarted"}
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {"action": action.to_dict(), "result": "failed", "error": result.stderr}
                    )
                    failed += 1

            elif action.action_type == "start_jail_container":
                result = subprocess.run(
                    ["docker", "start", action.target],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    details["actions"].append(
                        {"action": action.to_dict(), "result": "started"}
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {"action": action.to_dict(), "result": "failed", "error": result.stderr}
                    )
                    failed += 1

        except subprocess.TimeoutExpired:
            details["actions"].append(
                {"action": action.to_dict(), "result": "failed", "error": "operation timed out"}
            )
            failed += 1
        except Exception as e:
            details["actions"].append(
                {"action": action.to_dict(), "result": "failed", "error": str(e)}
            )
            failed += 1

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Fixed {succeeded} jail health issue(s)"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Fixed {succeeded} issue(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to fix {failed} issue(s)"

    return RemediationResult(
        check_name="jail_health",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )


if __name__ == "__main__":
    for result in check_jail_health():
        icon = {"pass": "\u2713", "warn": "\u26a0", "fail": "\u2717"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
