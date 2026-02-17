#!/usr/bin/env python3
"""
Cartography Health Check - Generate and verify building diagrams.

Generates diagrams for key buildings and stores them in the Museum.
This provides visual context for health reports and documentation.

Remediation:
- Generates missing diagrams automatically
- Updates stale diagrams (older than threshold)
"""

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

# Key buildings to generate diagrams for
KEY_BUILDINGS = [
    "controltower",
    "factory",
    "memory",
    "port",
    "postal",
    "streetsweeper",
]

# Diagrams are considered stale after this period
STALE_THRESHOLD = timedelta(days=1)

# Storage path
DIAGRAMS_DIR = Path.home() / ".autonomous" / "paradise-city" / "museum" / "diagrams"


# Remediation properties
CAN_REMEDIATE = True


def _get_stale_diagrams() -> list[tuple[str, Optional[datetime]]]:
    """
    Check which diagrams are missing or stale.

    Returns:
        List of (building, last_modified) tuples for missing/stale diagrams.
        last_modified is None if diagram doesn't exist.
    """
    stale = []
    now = datetime.now()

    for building in KEY_BUILDINGS:
        diagram_path = DIAGRAMS_DIR / f"{building}-map.txt"
        if not diagram_path.exists():
            stale.append((building, None))
        else:
            mtime = datetime.fromtimestamp(diagram_path.stat().st_mtime)
            if now - mtime > STALE_THRESHOLD:
                stale.append((building, mtime))

    return stale


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for missing/stale diagrams.

    Returns:
        RemediationPlan describing what would be generated
    """
    plan = RemediationPlan(
        check_name="cartography",
        requires_confirmation=False,  # Safe to generate diagrams
        estimated_impact="low",
    )

    stale = _get_stale_diagrams()
    for building, last_modified in stale:
        if last_modified is None:
            plan.actions.append(
                RemediationAction(
                    action_type="generate_diagram",
                    target=building,
                    description=f"Generate missing diagram for '{building}'",
                    reversible=True,
                    destructive=False,
                )
            )
        else:
            age_days = (datetime.now() - last_modified).days
            plan.actions.append(
                RemediationAction(
                    action_type="update_diagram",
                    target=building,
                    description=f"Update stale diagram for '{building}' ({age_days}d old)",
                    reversible=True,
                    destructive=False,
                )
            )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation by generating missing/stale diagrams.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="cartography",
            status=RemediationStatus.NOT_APPLICABLE,
            message="All key building diagrams are up to date",
        )

    if dry_run:
        return RemediationResult(
            check_name="cartography",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would generate/update {len(plan.actions)} diagram(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Import here to avoid circular imports
    try:
        from museum.auto_cartography import AutoCartography
    except ImportError:
        return RemediationResult(
            check_name="cartography",
            status=RemediationStatus.FAILED,
            message="Cannot import AutoCartography module",
            actions_attempted=0,
        )

    auto = AutoCartography()
    succeeded = 0
    failed = 0
    details: dict = {"actions": []}

    for action in plan.actions:
        result = auto.generate(action.target)
        if result["success"]:
            details["actions"].append(
                {
                    "action": action.to_dict(),
                    "result": "generated",
                    "artifact_id": result["artifact_id"],
                }
            )
            succeeded += 1
        else:
            details["actions"].append(
                {
                    "action": action.to_dict(),
                    "result": "failed",
                    "error": result["error"],
                }
            )
            failed += 1

    # Determine status
    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Generated {succeeded} diagram(s) successfully"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Generated {succeeded} diagram(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to generate {failed} diagram(s)"

    return RemediationResult(
        check_name="cartography",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )


def check_cartography() -> CheckResult:
    """
    Check that key building diagrams exist and are fresh.

    Returns:
        CheckResult with pass/fail status
    """
    start = time.monotonic()

    # Ensure diagrams dir exists
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)

    stale = _get_stale_diagrams()
    fresh_count = len(KEY_BUILDINGS) - len(stale)
    missing = [b for b, m in stale if m is None]
    outdated = [b for b, m in stale if m is not None]

    duration_ms = (time.monotonic() - start) * 1000

    if missing:
        return CheckResult(
            name="cartography",
            status=CheckStatus.WARNING,
            message=f"{len(missing)} diagram(s) missing: {', '.join(missing[:3])}",
            details={
                "fresh": fresh_count,
                "missing": missing,
                "outdated": outdated,
                "total_buildings": len(KEY_BUILDINGS),
            },
            duration_ms=duration_ms,
        )
    elif outdated:
        return CheckResult(
            name="cartography",
            status=CheckStatus.WARNING,
            message=f"{len(outdated)} diagram(s) outdated",
            details={
                "fresh": fresh_count,
                "missing": missing,
                "outdated": outdated,
                "total_buildings": len(KEY_BUILDINGS),
            },
            duration_ms=duration_ms,
        )
    else:
        return CheckResult(
            name="cartography",
            status=CheckStatus.PASSED,
            message=f"All {fresh_count} key diagrams are fresh",
            details={
                "fresh": fresh_count,
                "total_buildings": len(KEY_BUILDINGS),
            },
            duration_ms=duration_ms,
        )
