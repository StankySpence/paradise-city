"""
Street Sweeper Check: Circuit Breakers

Monitors circuit breaker states for all providers:
- Warns on OPEN breakers (provider is down)
- Reports half-open breakers (recovery in progress)
- Shows failure counts and recovery times
"""

from dataclasses import dataclass
from typing import Optional

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for circuit breaker issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="circuit_breakers",
        requires_confirmation=True,
        estimated_impact="medium",
    )

    try:
        from port.client import get_circuit_status

        breaker_status = get_circuit_status()

        if not breaker_status:
            return plan

        # Check for open or half-open circuits
        for provider, status in breaker_status.items():
            state = status.get("state", "unknown")
            failure_count = status.get("failure_count", 0)

            if state == "open":
                plan.actions.append(
                    RemediationAction(
                        action_type="reset_circuit",
                        target=provider,
                        description=(
                            f"Reset OPEN circuit for {provider} "
                            f"({failure_count} failures) - will attempt recovery"
                        ),
                        reversible=True,
                        destructive=False,
                    )
                )

            elif state == "half_open":
                # Half-open is already recovering, but we can force a reset
                plan.actions.append(
                    RemediationAction(
                        action_type="reset_circuit",
                        target=provider,
                        description=(
                            f"Reset HALF-OPEN circuit for {provider} "
                            f"to force immediate recovery attempt"
                        ),
                        reversible=True,
                        destructive=False,
                    )
                )

    except ImportError:
        pass  # Port client not available
    except Exception as e:
        plan.actions.append(
            RemediationAction(
                action_type="error",
                target="circuit_breakers",
                description=f"Failed to check circuit breakers: {e}",
                reversible=False,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for circuit breaker issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="circuit_breakers",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No circuit breaker issues to fix",
        )

    if dry_run:
        return RemediationResult(
            check_name="circuit_breakers",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would reset {len(plan.actions)} circuit(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details_dict = {"reset": [], "errors": []}

    try:
        from port.client import reset_circuit_breaker

        for action in plan.actions:
            try:
                if action.action_type == "reset_circuit":
                    provider = action.target
                    result = reset_circuit_breaker(provider)

                    if result:
                        details_dict["reset"].append(provider)
                        succeeded += 1
                    else:
                        details_dict["errors"].append(f"{provider}: reset returned False")
                        failed += 1

            except Exception as e:
                details_dict["errors"].append(f"{action.target}: {e}")
                failed += 1

    except ImportError:
        return RemediationResult(
            check_name="circuit_breakers",
            status=RemediationStatus.FAILED,
            message="Port client not available",
        )
    except Exception as e:
        return RemediationResult(
            check_name="circuit_breakers",
            status=RemediationStatus.FAILED,
            message=f"Error resetting circuits: {type(e).__name__}: {str(e)[:50]}",
        )

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Reset {succeeded} circuit breaker(s)"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Reset {succeeded} circuit(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to reset {failed} circuit(s)"

    return RemediationResult(
        check_name="circuit_breakers",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details_dict,
    )


def check_circuit_breakers() -> list[CheckResult]:
    """
    Check circuit breaker states from Port client.

    Returns:
        List of CheckResults for each circuit breaker
    """
    results = []

    try:
        from port.client import get_circuit_status

        breaker_status = get_circuit_status()

        if not breaker_status:
            results.append(
                CheckResult(
                    name="circuit_breakers.count",
                    status="pass",
                    message="No circuit breakers initialized yet",
                )
            )
            return results

        open_count = 0
        half_open_count = 0

        for provider, status in breaker_status.items():
            state = status.get("state", "unknown")
            failure_count = status.get("failure_count", 0)

            if state == "open":
                open_count += 1
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="fail",
                        message=f"Circuit OPEN for {provider} ({failure_count} failures)",
                        details=status,
                    )
                )
            elif state == "half_open":
                half_open_count += 1
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="warn",
                        message=f"Circuit HALF-OPEN for {provider} (recovering)",
                        details=status,
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="pass",
                        message=f"Circuit CLOSED for {provider}",
                        details=status,
                    )
                )

        # Summary check
        if open_count > 0:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="fail",
                    message=f"{open_count} circuit(s) OPEN - providers unavailable",
                )
            )
        elif half_open_count > 0:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="warn",
                    message=f"{half_open_count} circuit(s) recovering",
                )
            )
        else:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="pass",
                    message="All circuits healthy",
                )
            )

    except ImportError:
        results.append(
            CheckResult(
                name="circuit_breakers.import",
                status="warn",
                message="Port client not available - circuit breaker check skipped",
            )
        )
    except Exception as e:
        results.append(
            CheckResult(
                name="circuit_breakers.error",
                status="fail",
                message=f"Circuit breaker check failed: {e}",
            )
        )

    return results


if __name__ == "__main__":
    for result in check_circuit_breakers():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
