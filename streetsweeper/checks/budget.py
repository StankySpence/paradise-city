#!/usr/bin/env python3
"""
Budget Check - Monitor Governor budget status.

Checks the Governor's budget state and alerts on:
- Critical budget (< 10% remaining)
- Low budget (< 25% remaining)
- Gate closures (any building throttled)

Remediation:
- Reopens stuck/closed gates
- Resets budget if stuck at 0 (with confirmation)
"""

import time

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

# Thresholds
CRITICAL_THRESHOLD = 0.10  # 10%
LOW_THRESHOLD = 0.25  # 25%


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for budget issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="budget",
        requires_confirmation=True,
        estimated_impact="medium",
    )

    try:
        from controltower.governor import get_governor

        gov = get_governor()
        status = gov.status()

        # Check for stuck gates (closed but should be open given remaining budget)
        gates = status.get("gates", {})
        spent = status.get("spent", 0)
        total = status.get("total_budget", 25.0)
        remaining_pct = (total - spent) / total if total > 0 else 0

        # If budget is healthy but gates are closed, they're stuck
        if remaining_pct > LOW_THRESHOLD:
            for name, gate in gates.items():
                if gate.get("state") == "closed":
                    plan.actions.append(
                        RemediationAction(
                            action_type="reopen_gate",
                            target=name,
                            description=(
                                f"Reopen stuck gate '{name}' "
                                f"(budget is {remaining_pct:.0%} but gate is closed)"
                            ),
                            reversible=True,
                            destructive=False,
                        )
                    )

        # Check for budget completely stuck (spent > total, indicating state corruption)
        if spent > total and total > 0:
            plan.actions.append(
                RemediationAction(
                    action_type="reset_budget",
                    target="governor",
                    description=(
                        f"Reset corrupted budget state (spent ${spent:.2f} > total ${total:.2f})"
                    ),
                    reversible=False,
                    destructive=True,
                )
            )
            plan.estimated_impact = "high"

    except ImportError:
        pass  # Governor not available
    except Exception:
        pass  # Error getting status

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for budget issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="budget",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No budget issues to fix",
        )

    if dry_run:
        return RemediationResult(
            check_name="budget",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would perform {len(plan.actions)} action(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details: dict = {"actions": []}

    try:
        from controltower.governor import get_governor
        from controltower.governor.governor import GateState

        gov = get_governor()

        for action in plan.actions:
            try:
                if action.action_type == "reopen_gate":
                    # Reopen the gate
                    gate_name = action.target
                    if gate_name in gov.gates:
                        gov.gates[gate_name].state = GateState.OPEN
                        gov._save_state()
                        details["actions"].append(
                            {
                                "action": action.to_dict(),
                                "result": "reopened",
                            }
                        )
                        succeeded += 1
                    else:
                        details["actions"].append(
                            {
                                "action": action.to_dict(),
                                "result": "failed",
                                "error": f"Gate '{gate_name}' not found",
                            }
                        )
                        failed += 1

                elif action.action_type == "reset_budget":
                    # Reset the governor's budget tracking
                    gov.reset()
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "reset",
                        }
                    )
                    succeeded += 1

            except Exception as e:
                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "failed",
                        "error": str(e),
                    }
                )
                failed += 1

    except ImportError:
        return RemediationResult(
            check_name="budget",
            status=RemediationStatus.FAILED,
            message="Governor not available",
        )
    except Exception as e:
        return RemediationResult(
            check_name="budget",
            status=RemediationStatus.FAILED,
            message=f"Error fixing budget: {type(e).__name__}: {str(e)[:50]}",
        )

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Fixed {succeeded} budget issue(s)"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Fixed {succeeded} issue(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to fix {failed} issue(s)"

    return RemediationResult(
        check_name="budget",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )


def check_budget() -> CheckResult:
    """
    Check Governor budget status.

    Returns:
        CheckResult with budget health status
    """
    start = time.monotonic()

    try:
        from controltower.governor import get_governor

        gov = get_governor()
        status = gov.status()

        spent = status.get("spent", 0)
        total = status.get("total_budget", 25.0)
        remaining = total - spent
        remaining_pct = remaining / total if total > 0 else 0

        # Check gate states
        gates = status.get("gates", {})
        closed_gates = [name for name, gate in gates.items() if gate.get("state") == "closed"]

        duration_ms = (time.monotonic() - start) * 1000

        # Determine status
        if remaining_pct < CRITICAL_THRESHOLD:
            return CheckResult(
                name="budget",
                status=CheckStatus.FAILED,
                message=f"CRITICAL: Budget at {remaining_pct:.0%} (${remaining:.2f} remaining)",
                details={
                    "spent": spent,
                    "total": total,
                    "remaining": remaining,
                    "remaining_pct": remaining_pct,
                    "closed_gates": closed_gates,
                },
                duration_ms=duration_ms,
            )
        elif remaining_pct < LOW_THRESHOLD or closed_gates:
            msg = f"Budget at {remaining_pct:.0%} (${remaining:.2f} remaining)"
            if closed_gates:
                msg += f", {len(closed_gates)} gate(s) closed"
            return CheckResult(
                name="budget",
                status=CheckStatus.WARNING,
                message=msg,
                details={
                    "spent": spent,
                    "total": total,
                    "remaining": remaining,
                    "remaining_pct": remaining_pct,
                    "closed_gates": closed_gates,
                },
                duration_ms=duration_ms,
            )
        else:
            return CheckResult(
                name="budget",
                status=CheckStatus.PASSED,
                message=f"Budget healthy: {remaining_pct:.0%} (${remaining:.2f} remaining)",
                details={
                    "spent": spent,
                    "total": total,
                    "remaining": remaining,
                    "remaining_pct": remaining_pct,
                },
                duration_ms=duration_ms,
            )

    except ImportError:
        duration_ms = (time.monotonic() - start) * 1000
        return CheckResult(
            name="budget",
            status=CheckStatus.SKIPPED,
            message="Governor not available",
            duration_ms=duration_ms,
        )
    except Exception as e:
        duration_ms = (time.monotonic() - start) * 1000
        return CheckResult(
            name="budget",
            status=CheckStatus.FAILED,
            message=f"Error checking budget: {type(e).__name__}: {str(e)[:50]}",
            duration_ms=duration_ms,
        )
