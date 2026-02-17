#!/usr/bin/env python3
"""
Orphan Detection Check - Find stale work items.

Checks for orphaned work in the WorkRegistry:
- Work that's been active for too long (likely stuck/crashed)
- Provides visibility into potential resource leaks

Remediation:
- Clears orphaned work items from the registry (marks them as stale/abandoned)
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
WARN_HOURS = 1.0  # Warning after 1 hour
CRITICAL_HOURS = 4.0  # Critical after 4 hours


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for orphaned work.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="orphans",
        requires_confirmation=True,
        estimated_impact="low",
    )

    try:
        from controltower.registry import get_registry

        registry = get_registry()

        # Get orphans that would be cleared (4+ hours old)
        orphaned = registry.get_orphaned(max_age_hours=CRITICAL_HOURS)

        for work in orphaned:
            age_hours = (time.time() - work.started_at.timestamp()) / 3600
            plan.actions.append(
                RemediationAction(
                    action_type="clear_orphan",
                    target=work.work_id,
                    description=(
                        f"Clear orphaned work '{work.work_id}' from {work.building} "
                        f"(age: {age_hours:.1f}h, desc: {work.description[:30] if work.description else 'N/A'})"
                    ),
                    reversible=False,  # Can't restore orphaned state
                    destructive=False,  # Just clearing tracking, not actual work
                )
            )

        if plan.actions:
            plan.estimated_impact = "medium"

    except ImportError:
        pass  # Registry not available
    except Exception:
        pass  # Error getting orphans

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for orphaned work.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="orphans",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No orphaned work to clear",
        )

    if dry_run:
        return RemediationResult(
            check_name="orphans",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would clear {len(plan.actions)} orphaned item(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    try:
        from controltower.registry import get_registry

        registry = get_registry()

        cleared = registry.clear_orphaned(max_age_hours=CRITICAL_HOURS)

        return RemediationResult(
            check_name="orphans",
            status=RemediationStatus.SUCCESS,
            message=f"Cleared {cleared} orphaned work item(s)",
            actions_attempted=len(plan.actions),
            actions_succeeded=cleared,
            actions_failed=len(plan.actions) - cleared,
            details={"cleared_count": cleared},
        )

    except ImportError:
        return RemediationResult(
            check_name="orphans",
            status=RemediationStatus.FAILED,
            message="WorkRegistry not available",
        )
    except Exception as e:
        return RemediationResult(
            check_name="orphans",
            status=RemediationStatus.FAILED,
            message=f"Error clearing orphans: {type(e).__name__}: {str(e)[:50]}",
        )


def check_orphaned_work() -> CheckResult:
    """
    Check for orphaned work items in the Registry.

    Returns:
        CheckResult with orphan status
    """
    start = time.monotonic()

    try:
        from controltower.registry import get_registry

        registry = get_registry()

        orphaned_1h = registry.get_orphaned(max_age_hours=WARN_HOURS)
        orphaned_4h = registry.get_orphaned(max_age_hours=CRITICAL_HOURS)
        all_active = registry.get_all_active()

        duration_ms = (time.monotonic() - start) * 1000

        # Prepare details
        details = {
            "total_active": len(all_active),
            "orphaned_1h": len(orphaned_1h),
            "orphaned_4h": len(orphaned_4h),
        }

        if orphaned_4h:
            details["critical_orphans"] = [
                {
                    "work_id": w.work_id,
                    "building": w.building,
                    "started_at": w.started_at.isoformat(),
                    "description": w.description[:50] if w.description else "",
                }
                for w in orphaned_4h[:5]  # First 5
            ]

        if orphaned_4h:
            return CheckResult(
                name="orphans",
                status=CheckStatus.FAILED,
                message=f"CRITICAL: {len(orphaned_4h)} orphan(s) > 4h old",
                details=details,
                duration_ms=duration_ms,
            )
        elif orphaned_1h:
            return CheckResult(
                name="orphans",
                status=CheckStatus.WARNING,
                message=f"{len(orphaned_1h)} orphan(s) > 1h old",
                details=details,
                duration_ms=duration_ms,
            )
        else:
            return CheckResult(
                name="orphans",
                status=CheckStatus.PASSED,
                message=f"No orphaned work ({len(all_active)} active items)",
                details=details,
                duration_ms=duration_ms,
            )

    except ImportError:
        duration_ms = (time.monotonic() - start) * 1000
        return CheckResult(
            name="orphans",
            status=CheckStatus.SKIPPED,
            message="WorkRegistry not available",
            duration_ms=duration_ms,
        )
    except Exception as e:
        duration_ms = (time.monotonic() - start) * 1000
        return CheckResult(
            name="orphans",
            status=CheckStatus.FAILED,
            message=f"Error checking orphans: {type(e).__name__}: {str(e)[:50]}",
            duration_ms=duration_ms,
        )
