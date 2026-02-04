"""
Street Sweeper Check: Traces

Monitors trace file accumulation and health:
- Checks trace directory exists
- Reports trace file count and size
- Cleans up stale trace files (older than 7 days)
"""

import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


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
                details={"file_count": file_count, "total_size_mb": round(total_size / 1024 / 1024, 2)},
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
        recent_files = [f for f in trace_files if datetime.fromtimestamp(f.stat().st_mtime) > recent_cutoff]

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
