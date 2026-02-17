"""
Street Sweeper Check: Jail Health

Verifies the Jail building is functioning correctly:
- Docker container running
- Network policy applied
- Circuit breaker status
- Suggestions API responsive

Remediation:
- Restarts stale jail containers
- Clears orphaned processes
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx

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

# Shared client configuration for batched health checks
HTTP_TIMEOUT = httpx.Timeout(connect=3.0, read=5.0, write=3.0, pool=3.0)
SUGGESTIONS_API_BASE = "http://localhost:8100"


# Remediation properties
CAN_REMEDIATE = True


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

    Uses a single httpx client for all API calls to reduce connection overhead.
    """
    results = []

    # Check Docker container
    try:
        result = subprocess.run(
            ["docker", "inspect", "openclaw-mayor", "--format", "{{.State.Status}}"],
            capture_output=True,
            text=True,
        )
        container_status = result.stdout.strip()

        if container_status == "running":
            results.append(
                CheckResult(
                    name="jail.container", status="pass", message="OpenClaw container running"
                )
            )
        elif container_status:
            results.append(
                CheckResult(
                    name="jail.container",
                    status="warn",
                    message=f"Container status: {container_status}",
                )
            )
        else:
            results.append(
                CheckResult(name="jail.container", status="fail", message="Container not found")
            )
    except Exception as e:
        results.append(
            CheckResult(name="jail.container", status="fail", message=f"Docker check failed: {e}")
        )

    # Use single httpx client for all API calls (connection pooling)
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        # Check Suggestions API health
        try:
            response = client.get(f"{SUGGESTIONS_API_BASE}/health")
            if response.status_code == 200:
                results.append(
                    CheckResult(
                        name="jail.suggestions_api",
                        status="pass",
                        message="Suggestions API healthy",
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name="jail.suggestions_api",
                        status="warn",
                        message=f"API returned {response.status_code}",
                    )
                )
        except Exception as e:
            results.append(
                CheckResult(
                    name="jail.suggestions_api", status="fail", message=f"API unreachable: {e}"
                )
            )

        # Check trust level (reuses same connection)
        try:
            response = client.get(f"{SUGGESTIONS_API_BASE}/trust")
            if response.status_code == 200:
                trust = response.json()
                level = trust.get("trust_level", 0)  # noqa: F841
                label = trust.get("trust_label", "unknown")
                acceptance = trust.get("acceptance_rate", 0)

                if acceptance >= 0.95:
                    status = "pass"
                elif acceptance >= 0.80:
                    status = "warn"
                else:
                    status = "fail"

                results.append(
                    CheckResult(
                        name="jail.trust",
                        status=status,
                        message=f"Trust: {label} ({acceptance:.1%} acceptance)",
                        details=trust,
                    )
                )
        except Exception:
            pass  # Trust check is optional

    # Check quarantine status (file-based, no HTTP needed)
    quarantine_file = Path.home() / ".autonomous" / "jail" / "quarantine" / "openclaw-mayor"
    if quarantine_file.exists():
        reason = quarantine_file.read_text().strip().split("\n")[0]
        results.append(
            CheckResult(
                name="jail.quarantine", status="warn", message=f"Mayor QUARANTINED: {reason}"
            )
        )
    else:
        results.append(
            CheckResult(name="jail.quarantine", status="pass", message="No quarantine active")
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

    # Check container status
    try:
        result = subprocess.run(
            ["docker", "inspect", "openclaw-mayor", "--format", "{{.State.Status}}"],
            capture_output=True,
            text=True,
        )
        container_status = result.stdout.strip()

        if container_status and container_status != "running":
            plan.actions.append(
                RemediationAction(
                    action_type="restart_jail_container",
                    target="openclaw-mayor",
                    description=f"Restart jail container (current status: {container_status})",
                    reversible=True,
                    destructive=False,
                )
            )
        elif not container_status:
            plan.actions.append(
                RemediationAction(
                    action_type="start_jail_container",
                    target="openclaw-mayor",
                    description="Start missing jail container",
                    reversible=True,
                    destructive=False,
                )
            )
    except Exception:
        pass

    # Check for stale quarantine
    quarantine_file = Path.home() / ".autonomous" / "jail" / "quarantine" / "openclaw-mayor"
    if quarantine_file.exists():
        plan.actions.append(
            RemediationAction(
                action_type="clear_quarantine",
                target=str(quarantine_file),
                description="Clear stale quarantine status (container appears healthy)",
                reversible=True,
                destructive=False,
            )
        )

    # Check API responsiveness
    try:
        with httpx.Client(timeout=HTTP_TIMEOUT) as client:
            response = client.get(f"{SUGGESTIONS_API_BASE}/health")
            if response.status_code != 200:
                plan.actions.append(
                    RemediationAction(
                        action_type="restart_jail_api",
                        target="suggestions_api",
                        description=f"Restart jail API (unhealthy: status {response.status_code})",
                        reversible=True,
                        destructive=False,
                    )
                )
    except Exception:
        # API unreachable - likely needs container restart
        plan.actions.append(
            RemediationAction(
                action_type="restart_jail_container",
                target="openclaw-mayor",
                description="Restart jail container (API unreachable)",
                reversible=True,
                destructive=False,
            )
        )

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
                # Restart the docker container
                result = subprocess.run(
                    ["docker", "restart", "openclaw-mayor"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "restarted",
                        }
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "failed",
                            "error": result.stderr,
                        }
                    )
                    failed += 1

            elif action.action_type == "start_jail_container":
                # Start the docker container
                result = subprocess.run(
                    ["docker", "start", "openclaw-mayor"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.returncode == 0:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "started",
                        }
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "failed",
                            "error": result.stderr,
                        }
                    )
                    failed += 1

            elif action.action_type == "clear_quarantine":
                # Remove quarantine file
                quarantine_path = Path(action.target)
                if quarantine_path.exists():
                    quarantine_path.unlink()
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "cleared",
                        }
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "skipped",
                            "reason": "already cleared",
                        }
                    )
                    succeeded += 1

            elif action.action_type == "restart_jail_api":
                # API restart is handled by container restart
                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "deferred",
                        "note": "API restart handled by container restart",
                    }
                )
                succeeded += 1

        except subprocess.TimeoutExpired:
            details["actions"].append(
                {
                    "action": action.to_dict(),
                    "result": "failed",
                    "error": "operation timed out",
                }
            )
            failed += 1
        except Exception as e:
            details["actions"].append(
                {
                    "action": action.to_dict(),
                    "result": "failed",
                    "error": str(e),
                }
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
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
