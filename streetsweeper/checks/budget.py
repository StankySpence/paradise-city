#!/usr/bin/env python3
"""
Budget Check - Monitor Governor budget status.

Checks the Governor's budget state and alerts on:
- Critical budget (< 10% remaining)
- Low budget (< 25% remaining)
- Gate closures (any building throttled)
"""

import time
from ..sweeper import CheckResult, CheckStatus


# Thresholds
CRITICAL_THRESHOLD = 0.10  # 10%
LOW_THRESHOLD = 0.25       # 25%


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
        closed_gates = [
            name for name, gate in gates.items()
            if gate.get("state") == "closed"
        ]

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
