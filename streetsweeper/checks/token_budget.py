"""
Street Sweeper Check: Token Budget

Monitors Governor token budget state:
- Warns on budget pressure levels
- Tracks per-building quotas
- Reports gate states
"""

from dataclasses import dataclass
from typing import Optional

# Import Governor
try:
    from controltower.governor.governor import Governor, PressureLevel, GateState

    GOVERNOR_AVAILABLE = True
except ImportError:
    GOVERNOR_AVAILABLE = False
    Governor = None
    PressureLevel = None
    GateState = None


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_token_budget() -> list[CheckResult]:
    """
    Check token budget status from Governor.

    Returns:
        List of CheckResult for budget health
    """
    results = []

    if not GOVERNOR_AVAILABLE:
        results.append(
            CheckResult(
                name="token_budget.status",
                status="warn",
                message="Governor not available - budget tracking disabled",
            )
        )
        return results

    try:
        governor = Governor()
        status = governor.status()

        # Overall budget status
        remaining_pct = status["remaining_percent"]
        pressure = status["pressure"]

        if pressure == "critical":
            budget_status = "fail"
            budget_msg = f"CRITICAL: Only ${status['remaining']:.2f} remaining ({remaining_pct:.1f}%)"
        elif pressure == "high":
            budget_status = "warn"
            budget_msg = f"HIGH pressure: ${status['remaining']:.2f} remaining ({remaining_pct:.1f}%)"
        elif pressure == "medium":
            budget_status = "warn"
            budget_msg = f"MEDIUM pressure: ${status['remaining']:.2f} remaining ({remaining_pct:.1f}%)"
        else:
            budget_status = "pass"
            budget_msg = f"Budget healthy: ${status['remaining']:.2f} remaining ({remaining_pct:.1f}%)"

        results.append(
            CheckResult(
                name="token_budget.overall",
                status=budget_status,
                message=budget_msg,
                details={
                    "total": status["total_budget"],
                    "spent": status["spent"],
                    "remaining": status["remaining"],
                    "remaining_percent": remaining_pct,
                    "pressure": pressure,
                    "checkpoints": status["checkpoints"],
                },
            )
        )

        # Check gate states
        closed_gates = []
        throttled_gates = []

        for building, gate_info in status.get("gates", {}).items():
            gate_state = gate_info.get("state", "open")
            if gate_state == "closed":
                closed_gates.append(building)
            elif gate_state == "throttle":
                throttled_gates.append(building)

        if closed_gates:
            results.append(
                CheckResult(
                    name="token_budget.gates",
                    status="fail",
                    message=f"Gates CLOSED for: {', '.join(closed_gates)}",
                    details={"closed": closed_gates, "throttled": throttled_gates},
                )
            )
        elif throttled_gates:
            results.append(
                CheckResult(
                    name="token_budget.gates",
                    status="warn",
                    message=f"Gates THROTTLED for: {', '.join(throttled_gates)}",
                    details={"closed": closed_gates, "throttled": throttled_gates},
                )
            )
        else:
            results.append(
                CheckResult(
                    name="token_budget.gates",
                    status="pass",
                    message="All gates open",
                )
            )

        # Check for buildings nearing quota
        for building, gate_info in status.get("gates", {}).items():
            quota_pct = gate_info.get("quota_percent", 0)
            spent = gate_info.get("spent", 0)
            if quota_pct > 0:
                quota_dollars = status["total_budget"] * (quota_pct / 100)
                if quota_dollars > 0:
                    used_pct = (spent / quota_dollars) * 100
                    if used_pct >= 90:
                        results.append(
                            CheckResult(
                                name=f"token_budget.quota.{building}",
                                status="warn",
                                message=f"{building} at {used_pct:.0f}% of quota (${spent:.2f}/${quota_dollars:.2f})",
                            )
                        )

    except Exception as e:
        results.append(
            CheckResult(
                name="token_budget.status",
                status="fail",
                message=f"Failed to check Governor: {e}",
            )
        )

    return results


if __name__ == "__main__":
    for result in check_token_budget():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
