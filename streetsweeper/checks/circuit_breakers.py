"""
Street Sweeper Check: Circuit Breakers

Monitors circuit breaker states across providers:
- Warns on OPEN breakers (provider failures)
- Reports HALF_OPEN breakers (recovery in progress)
- Tracks total rejections and failures
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Import circuit breaker utilities
from jail.circuit_breaker.breaker import list_breakers, CircuitState


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_circuit_breakers() -> list[CheckResult]:
    """
    Check status of all circuit breakers.

    Returns:
        List of CheckResult for each breaker + summary
    """
    results = []
    breakers = list_breakers()

    if not breakers:
        results.append(
            CheckResult(
                name="circuit_breakers.status",
                status="pass",
                message="No circuit breakers registered",
            )
        )
        return results

    open_count = 0
    half_open_count = 0
    total_failures = 0
    total_rejections = 0

    for breaker in breakers:
        total_failures += breaker.total_failures
        total_rejections += breaker.total_rejected

        if breaker.state == CircuitState.OPEN:
            open_count += 1
            results.append(
                CheckResult(
                    name=f"circuit_breakers.{breaker.name}",
                    status="fail",
                    message=f"Circuit OPEN - {breaker.total_failures} failures, {breaker.total_rejected} rejected",
                    details=breaker.to_dict(),
                )
            )
        elif breaker.state == CircuitState.HALF_OPEN:
            half_open_count += 1
            results.append(
                CheckResult(
                    name=f"circuit_breakers.{breaker.name}",
                    status="warn",
                    message=f"Circuit HALF_OPEN - testing recovery ({breaker.success_count} successes)",
                    details=breaker.to_dict(),
                )
            )
        else:
            # CLOSED - normal operation
            if breaker.failure_count > 0:
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{breaker.name}",
                        status="warn",
                        message=f"Circuit closed but has {breaker.failure_count} recent failures",
                        details=breaker.to_dict(),
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{breaker.name}",
                        status="pass",
                        message="Circuit healthy",
                        details=breaker.to_dict(),
                    )
                )

    # Summary result
    if open_count > 0:
        summary_status = "fail"
        summary_msg = f"{open_count} circuit(s) OPEN - provider failures detected"
    elif half_open_count > 0:
        summary_status = "warn"
        summary_msg = f"{half_open_count} circuit(s) recovering"
    else:
        summary_status = "pass"
        summary_msg = f"All {len(breakers)} circuits healthy"

    results.insert(
        0,
        CheckResult(
            name="circuit_breakers.summary",
            status=summary_status,
            message=summary_msg,
            details={
                "total_breakers": len(breakers),
                "open": open_count,
                "half_open": half_open_count,
                "total_failures": total_failures,
                "total_rejections": total_rejections,
            },
        ),
    )

    return results


if __name__ == "__main__":
    for result in check_circuit_breakers():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
