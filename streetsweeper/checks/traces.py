"""
Street Sweeper Check: Traces

Monitors trace file accumulation and health:
- Checks trace directory exists
- Reports trace file count and size
- Cleans up stale trace files (older than 7 days)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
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


TRACES_DIR = Path.home() / ".autonomous" / "paradise-city" / "traces"
STALE_DAYS = 7  # Files older than this are considered stale
MAX_FILES_WARN = 100  # Warn if more than this many files
MAX_FILES_FAIL = 500  # Fail if more than this many files


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for trace file cleanup.

    Returns:
        RemediationPlan describing what would be cleaned up
    """
    plan = RemediationPlan(
        check_name="traces",
        requires_confirmation=True,
        estimated_impact="low",
    )

    try:
        if not TRACES_DIR.exists():
            return plan

        trace_files = list(TRACES_DIR.glob("*.jsonl"))
        cutoff = datetime.now() - timedelta(days=STALE_DAYS)
        stale_files = []

        for f in trace_files:
            try:
                mtime = datetime.fromtimestamp(f.stat().st_mtime)
                if mtime < cutoff:
                    stale_files.append(f)
            except OSError:
                continue

        if stale_files:
            total_size = sum(f.stat().st_size for f in stale_files)
            size_mb = total_size / 1024 / 1024

            plan.actions.append(
                RemediationAction(
                    action_type="delete_stale_traces",
                    target=str(TRACES_DIR),
                    description=(
                        f"Delete {len(stale_files)} stale trace file(s) "
                        f"older than {STALE_DAYS} days ({size_mb:.1f} MB)"
                    ),
                    reversible=False,
                    destructive=True,
                )
            )

        # Check for excessive file count
        if len(trace_files) >= MAX_FILES_WARN:
            # Count how many would remain after stale cleanup
            remaining = len(trace_files) - len(stale_files)
            if remaining >= MAX_FILES_WARN:
                # Need to archive old files beyond just stale
                archive_count = remaining - MAX_FILES_WARN // 2
                plan.actions.append(
                    RemediationAction(
                        action_type="archive_old_traces",
                        target=str(TRACES_DIR),
                        description=(
                            f"Archive {archive_count} older trace file(s) "
                            f"to reduce file count from {remaining} to ~{MAX_FILES_WARN // 2}"
                        ),
                        reversible=True,
                        destructive=False,
                    )
                )
                plan.estimated_impact = "medium"

    except Exception as e:
        plan.actions.append(
            RemediationAction(
                action_type="error",
                target="traces",
                description=f"Failed to analyze traces: {e}",
                reversible=False,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for trace files.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="traces",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No trace cleanup needed",
        )

    if dry_run:
        return RemediationResult(
            check_name="traces",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would perform {len(plan.actions)} action(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details_dict = {"deleted": [], "archived": [], "errors": []}

    try:
        if not TRACES_DIR.exists():
            return RemediationResult(
                check_name="traces",
                status=RemediationStatus.NOT_APPLICABLE,
                message="Traces directory does not exist",
            )

        trace_files = list(TRACES_DIR.glob("*.jsonl"))
        cutoff = datetime.now() - timedelta(days=STALE_DAYS)

        for action in plan.actions:
            try:
                if action.action_type == "delete_stale_traces":
                    # Delete stale files
                    deleted_count = 0
                    for f in trace_files:
                        try:
                            mtime = datetime.fromtimestamp(f.stat().st_mtime)
                            if mtime < cutoff:
                                f.unlink()
                                details_dict["deleted"].append(str(f.name))
                                deleted_count += 1
                        except OSError as e:
                            details_dict["errors"].append(f"{f.name}: {e}")
                            continue

                    if deleted_count > 0:
                        succeeded += 1
                    else:
                        failed += 1

                elif action.action_type == "archive_old_traces":
                    # Archive old files (move to archive subdir)
                    archive_dir = TRACES_DIR / "archive"
                    archive_dir.mkdir(exist_ok=True)

                    # Sort by mtime, archive oldest
                    remaining_files = [f for f in trace_files if f.exists()]
                    remaining_files.sort(key=lambda f: f.stat().st_mtime)

                    # Archive beyond the warning threshold
                    to_archive = remaining_files[: len(remaining_files) - MAX_FILES_WARN // 2]

                    archived_count = 0
                    for f in to_archive:
                        try:
                            dest = archive_dir / f.name
                            f.rename(dest)
                            details_dict["archived"].append(str(f.name))
                            archived_count += 1
                        except OSError as e:
                            details_dict["errors"].append(f"{f.name}: {e}")
                            continue

                    if archived_count > 0:
                        succeeded += 1
                    else:
                        failed += 1

            except Exception as e:
                details_dict["errors"].append(f"{action.action_type}: {e}")
                failed += 1

    except Exception as e:
        return RemediationResult(
            check_name="traces",
            status=RemediationStatus.FAILED,
            message=f"Error during trace cleanup: {type(e).__name__}: {str(e)[:50]}",
        )

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Cleaned up traces: {len(details_dict['deleted'])} deleted, {len(details_dict['archived'])} archived"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Partial cleanup: {succeeded} succeeded, {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Cleanup failed: {failed} error(s)"

    return RemediationResult(
        check_name="traces",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details_dict,
    )


def check_traces() -> list[CheckResult]:
    """
    Check trace file health and cleanup stale files.

    Returns:
        List of CheckResults for trace status
    """
    results = []

    # Check directory exists
    if not TRACES_DIR.exists():
        results.append(
            CheckResult(
                name="traces.directory",
                status="pass",
                message="Traces directory not created yet (no traces recorded)",
            )
        )
        return results

    try:
        # Count files and calculate total size
        trace_files = list(TRACES_DIR.glob("*.jsonl"))
        file_count = len(trace_files)
        total_size = sum(f.stat().st_size for f in trace_files)

        # Report file count
        if file_count >= MAX_FILES_FAIL:
            status = "fail"
            message = f"Too many trace files: {file_count} (cleanup needed)"
        elif file_count >= MAX_FILES_WARN:
            status = "warn"
            message = f"Many trace files: {file_count}"
        else:
            status = "pass"
            message = f"Trace files: {file_count}"

        results.append(
            CheckResult(
                name="traces.count",
                status=status,
                message=message,
                details={
                    "file_count": file_count,
                    "total_size_mb": round(total_size / 1024 / 1024, 2),
                },
            )
        )

        # Report total size
        size_mb = total_size / 1024 / 1024
        if size_mb > 100:
            status = "warn"
            message = f"Trace files: {size_mb:.1f} MB (consider cleanup)"
        else:
            status = "pass"
            message = f"Trace files: {size_mb:.1f} MB"

        results.append(
            CheckResult(
                name="traces.size",
                status=status,
                message=message,
            )
        )

        # Find and optionally cleanup stale files
        cutoff = datetime.now() - timedelta(days=STALE_DAYS)
        stale_files = []
        for f in trace_files:
            mtime = datetime.fromtimestamp(f.stat().st_mtime)
            if mtime < cutoff:
                stale_files.append(f)

        if stale_files:
            # Cleanup stale files
            for f in stale_files:
                try:
                    f.unlink()
                except OSError:
                    pass

            results.append(
                CheckResult(
                    name="traces.cleanup",
                    status="pass",
                    message=f"Cleaned up {len(stale_files)} stale trace files (>{STALE_DAYS} days old)",
                )
            )
        else:
            results.append(
                CheckResult(
                    name="traces.stale",
                    status="pass",
                    message="No stale trace files found",
                )
            )

        # Check for recent traces (activity indicator)
        recent_cutoff = datetime.now() - timedelta(hours=24)
        recent_files = [
            f for f in trace_files if datetime.fromtimestamp(f.stat().st_mtime) > recent_cutoff
        ]

        if recent_files:
            results.append(
                CheckResult(
                    name="traces.recent",
                    status="pass",
                    message=f"{len(recent_files)} trace(s) in last 24h (system active)",
                )
            )
        else:
            results.append(
                CheckResult(
                    name="traces.recent",
                    status="pass",
                    message="No recent traces (system may be idle)",
                )
            )

    except Exception as e:
        results.append(
            CheckResult(
                name="traces.error",
                status="fail",
                message=f"Traces check failed: {e}",
            )
        )

    return results


if __name__ == "__main__":
    for result in check_traces():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
