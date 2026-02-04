"""
Street Sweeper Check: Traces

Monitors trace file health:
- Warns on excessive trace accumulation
- Reports trace file sizes
- Optionally cleans up old traces
"""

from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

# Trace storage location
TRACES_DIR = Path.home() / ".autonomous" / "paradise-city" / "traces"
MAX_TRACE_FILES = 30  # Warn if more than this many files
MAX_TRACE_SIZE_MB = 50  # Warn if total size exceeds this
STALE_DAYS = 7  # Traces older than this are considered stale


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_traces(cleanup_stale: bool = False) -> list[CheckResult]:
    """
    Check trace file health.

    Args:
        cleanup_stale: If True, remove trace files older than STALE_DAYS

    Returns:
        List of CheckResult for trace health
    """
    results = []

    if not TRACES_DIR.exists():
        results.append(
            CheckResult(
                name="traces.directory",
                status="pass",
                message="Traces directory not created yet (no traces)",
            )
        )
        return results

    # Gather trace file stats
    trace_files = list(TRACES_DIR.glob("*.jsonl"))
    total_size_bytes = sum(f.stat().st_size for f in trace_files)
    total_size_mb = total_size_bytes / (1024 * 1024)

    # Count stale files
    cutoff = datetime.now() - timedelta(days=STALE_DAYS)
    stale_files = [f for f in trace_files if datetime.fromtimestamp(f.stat().st_mtime) < cutoff]

    # File count check
    if len(trace_files) > MAX_TRACE_FILES:
        results.append(
            CheckResult(
                name="traces.count",
                status="warn",
                message=f"{len(trace_files)} trace files (consider cleanup)",
                details={"count": len(trace_files), "max": MAX_TRACE_FILES},
            )
        )
    else:
        results.append(
            CheckResult(
                name="traces.count",
                status="pass",
                message=f"{len(trace_files)} trace files",
                details={"count": len(trace_files), "max": MAX_TRACE_FILES},
            )
        )

    # Size check
    if total_size_mb > MAX_TRACE_SIZE_MB:
        results.append(
            CheckResult(
                name="traces.size",
                status="warn",
                message=f"Traces using {total_size_mb:.1f}MB (limit: {MAX_TRACE_SIZE_MB}MB)",
                details={"size_mb": round(total_size_mb, 2), "max_mb": MAX_TRACE_SIZE_MB},
            )
        )
    else:
        results.append(
            CheckResult(
                name="traces.size",
                status="pass",
                message=f"Traces using {total_size_mb:.1f}MB",
                details={"size_mb": round(total_size_mb, 2), "max_mb": MAX_TRACE_SIZE_MB},
            )
        )

    # Stale files check
    if stale_files:
        if cleanup_stale:
            # Clean up stale files
            for f in stale_files:
                f.unlink()
            results.append(
                CheckResult(
                    name="traces.stale",
                    status="pass",
                    message=f"Cleaned up {len(stale_files)} stale trace files",
                    details={"cleaned": len(stale_files)},
                )
            )
        else:
            results.append(
                CheckResult(
                    name="traces.stale",
                    status="warn",
                    message=f"{len(stale_files)} trace files older than {STALE_DAYS} days",
                    details={"stale_count": len(stale_files), "stale_days": STALE_DAYS},
                )
            )
    else:
        results.append(
            CheckResult(
                name="traces.stale",
                status="pass",
                message="No stale trace files",
            )
        )

    # Summary
    overall_status = "pass"
    if any(r.status == "warn" for r in results):
        overall_status = "warn"
    if any(r.status == "fail" for r in results):
        overall_status = "fail"

    results.insert(
        0,
        CheckResult(
            name="traces.summary",
            status=overall_status,
            message=f"{len(trace_files)} files, {total_size_mb:.1f}MB total",
            details={
                "file_count": len(trace_files),
                "total_size_mb": round(total_size_mb, 2),
                "stale_count": len(stale_files),
            },
        ),
    )

    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Check trace file health")
    parser.add_argument("--cleanup", action="store_true", help="Clean up stale traces")
    args = parser.parse_args()

    for result in check_traces(cleanup_stale=args.cleanup):
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
