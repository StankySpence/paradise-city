#!/usr/bin/env python3
"""
Orphan Detection Check - Find stale work items.

Checks for orphaned work in the WorkRegistry:
- Work that's been active for too long (likely stuck/crashed)
- Provides visibility into potential resource leaks
"""

import time
from ..sweeper import CheckResult, CheckStatus


# Thresholds
WARN_HOURS = 1.0   # Warning after 1 hour
CRITICAL_HOURS = 4.0  # Critical after 4 hours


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
