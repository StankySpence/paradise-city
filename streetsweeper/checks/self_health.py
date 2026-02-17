#!/usr/bin/env python3
"""
Street Sweeper Self-Health Check (Gap 7.3)

What if Street Sweeper itself crashes?

This check:
1. Verifies the sweeper can write to its data directory
2. Checks that previous sweeps completed (no half-written reports)
3. Monitors sweeper memory/resource usage
4. Maintains a heartbeat file that external monitors can check

USAGE:
    from streetsweeper.checks.self_health import check_self_health

    result = check_self_health()
"""

import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Import from parent for types
try:
    from ..sweeper import CheckResult, CheckStatus
except ImportError:
    from streetsweeper.sweeper import CheckResult, CheckStatus

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)

# Configuration
SWEEPER_DIR = Path.home() / ".autonomous" / "paradise-city" / "streetsweeper"
HEARTBEAT_FILE = SWEEPER_DIR / "heartbeat.json"
HEARTBEAT_MAX_AGE_SECONDS = 300  # 5 minutes
MAX_MEMORY_MB = 500  # Alert if using more than 500MB


# Remediation properties
CAN_REMEDIATE = True


def check_self_health() -> CheckResult:
    """
    Check Street Sweeper's own health.

    Verifies:
    1. Can write to data directory
    2. No corrupted/half-written reports
    3. Memory usage is reasonable
    4. Heartbeat is being maintained

    Returns:
        CheckResult with self-health status
    """
    start_time = time.time()
    issues = []
    details = {}

    # 1. Check write permissions
    write_ok = _check_write_permissions()
    details["write_permissions"] = write_ok
    if not write_ok:
        issues.append("Cannot write to sweeper directory")

    # 2. Check for corrupted reports
    corrupted = _check_corrupted_reports()
    details["corrupted_reports"] = corrupted
    if corrupted:
        issues.append(f"Found {len(corrupted)} corrupted/incomplete reports")

    # 3. Check memory usage
    memory_mb = _get_memory_usage()
    details["memory_mb"] = memory_mb
    if memory_mb > MAX_MEMORY_MB:
        issues.append(f"High memory usage: {memory_mb}MB > {MAX_MEMORY_MB}MB")

    # 4. Check heartbeat freshness
    heartbeat_age = _check_heartbeat_age()
    details["heartbeat_age_seconds"] = heartbeat_age
    if heartbeat_age is not None and heartbeat_age > HEARTBEAT_MAX_AGE_SECONDS:
        issues.append(f"Stale heartbeat: {heartbeat_age}s old")

    # 5. Update heartbeat (this proves we're running)
    _update_heartbeat()

    duration_ms = (time.time() - start_time) * 1000

    if not issues:
        return CheckResult(
            name="self_health",
            status=CheckStatus.PASSED,
            message="Street Sweeper is healthy",
            details=details,
            duration_ms=duration_ms,
        )
    elif len(issues) == 1 and "heartbeat" in issues[0].lower():
        # Just a stale heartbeat is a warning, not failure
        return CheckResult(
            name="self_health",
            status=CheckStatus.WARNING,
            message=issues[0],
            details=details,
            duration_ms=duration_ms,
        )
    else:
        return CheckResult(
            name="self_health",
            status=CheckStatus.FAILED,
            message=f"Self-health issues: {'; '.join(issues)}",
            details=details,
            duration_ms=duration_ms,
        )


def _check_write_permissions() -> bool:
    """Check if we can write to the sweeper directory."""
    try:
        test_file = SWEEPER_DIR / ".write_test"
        test_file.write_text("test")
        test_file.unlink()
        return True
    except Exception:
        return False


def _check_corrupted_reports() -> list[str]:
    """Find corrupted or incomplete report files."""
    corrupted = []
    reports_dir = SWEEPER_DIR / "reports"

    if not reports_dir.exists():
        return corrupted

    for f in reports_dir.glob("sweep-*.json"):
        try:
            import json

            data = json.loads(f.read_text())
            # Check for required fields
            if not data.get("started_at") or not data.get("level"):
                corrupted.append(f.name)
        except Exception:
            corrupted.append(f.name)

    # Also check for tmp files (incomplete writes)
    for f in reports_dir.glob("*.tmp"):
        corrupted.append(f.name)

    return corrupted


def _get_memory_usage() -> float:
    """Get current process memory usage in MB."""
    try:
        import platform
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF)
        # macOS returns bytes, Linux returns KB
        if platform.system() == "Darwin":
            return usage.ru_maxrss / (1024 * 1024)  # bytes to MB on macOS
        else:
            return usage.ru_maxrss / 1024  # KB to MB on Linux
    except Exception:
        return 0.0


def _check_heartbeat_age() -> Optional[float]:
    """Get age of heartbeat file in seconds, or None if no heartbeat."""
    if not HEARTBEAT_FILE.exists():
        return None

    try:
        import json

        data = json.loads(HEARTBEAT_FILE.read_text())
        last_beat = datetime.fromisoformat(data.get("timestamp", ""))
        now = datetime.now(timezone.utc)
        # Make last_beat timezone-aware if it isn't
        if last_beat.tzinfo is None:
            last_beat = last_beat.replace(tzinfo=timezone.utc)
        return (now - last_beat).total_seconds()
    except Exception:
        return None


def _update_heartbeat():
    """Update the heartbeat file to prove we're running."""
    import json

    SWEEPER_DIR.mkdir(parents=True, exist_ok=True)

    heartbeat = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "python_version": sys.version,
    }

    tmp_path = HEARTBEAT_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(heartbeat, indent=2))
    tmp_path.rename(HEARTBEAT_FILE)


def get_heartbeat() -> Optional[dict]:
    """Read the current heartbeat (for external monitors)."""
    if not HEARTBEAT_FILE.exists():
        return None

    try:
        import json

        return json.loads(HEARTBEAT_FILE.read_text())
    except Exception:
        return None


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for self-health issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="self_health",
        requires_confirmation=False,
        estimated_impact="low",
    )

    # Check for corrupted reports
    corrupted = _check_corrupted_reports()
    if corrupted:
        for report in corrupted:
            plan.actions.append(
                RemediationAction(
                    action_type="delete_corrupted_report",
                    target=report,
                    description=f"Delete corrupted/incomplete report: {report}",
                    reversible=False,
                    destructive=True,
                )
            )

    # Check for stale heartbeat (restart would be needed but we can clear it)
    heartbeat_age = _check_heartbeat_age()
    if heartbeat_age is not None and heartbeat_age > HEARTBEAT_MAX_AGE_SECONDS:
        plan.actions.append(
            RemediationAction(
                action_type="clear_stale_heartbeat",
                target=str(HEARTBEAT_FILE),
                description=f"Clear stale heartbeat ({heartbeat_age:.0f}s old) and regenerate",
                reversible=False,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for self-health issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="self_health",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No self-health issues to fix",
        )

    if dry_run:
        return RemediationResult(
            check_name="self_health",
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
            if action.action_type == "delete_corrupted_report":
                reports_dir = SWEEPER_DIR / "reports"
                report_path = reports_dir / action.target
                if report_path.exists():
                    report_path.unlink()
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "deleted",
                        }
                    )
                    succeeded += 1
                else:
                    details["actions"].append(
                        {
                            "action": action.to_dict(),
                            "result": "skipped",
                            "reason": "file not found",
                        }
                    )
                    succeeded += 1

            elif action.action_type == "clear_stale_heartbeat":
                # Update the heartbeat to prove we're running
                _update_heartbeat()
                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "regenerated",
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

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Fixed {succeeded} self-health issue(s)"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Fixed {succeeded} issue(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to fix {failed} issue(s)"

    return RemediationResult(
        check_name="self_health",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )
