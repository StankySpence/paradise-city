"""
Street Sweeper Check: Circuit Breakers

Monitors circuit breaker states for all providers:
- Warns on OPEN breakers (provider is down)
- Reports half-open breakers (recovery in progress)
- Shows failure counts and recovery times
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_circuit_breakers() -> list[CheckResult]:
    """
    Check circuit breaker states from Port client.

    Returns:
        List of CheckResults for each circuit breaker
    """
    results = []

    try:
        from port.client import get_circuit_status

        breaker_status = get_circuit_status()

        if not breaker_status:
            results.append(
                CheckResult(
                    name="circuit_breakers.count",
                    status="pass",
                    message="No circuit breakers initialized yet",
                )
            )
            return results

        open_count = 0
        half_open_count = 0

        for provider, status in breaker_status.items():
            state = status.get("state", "unknown")
            failure_count = status.get("failure_count", 0)

            if state == "open":
                open_count += 1
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="fail",
                        message=f"Circuit OPEN for {provider} ({failure_count} failures)",
                        details=status,
                    )
                )
            elif state == "half_open":
                half_open_count += 1
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="warn",
                        message=f"Circuit HALF-OPEN for {provider} (recovering)",
                        details=status,
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name=f"circuit_breakers.{provider}",
                        status="pass",
                        message=f"Circuit CLOSED for {provider}",
                        details=status,
                    )
                )

        # Summary check
        if open_count > 0:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="fail",
                    message=f"{open_count} circuit(s) OPEN - providers unavailable",
                )
            )
        elif half_open_count > 0:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="warn",
                    message=f"{half_open_count} circuit(s) recovering",
                )
            )
        else:
            results.append(
                CheckResult(
                    name="circuit_breakers.summary",
                    status="pass",
                    message="All circuits healthy",
                )
            )

    except ImportError:
        results.append(
            CheckResult(
                name="circuit_breakers.import",
                status="warn",
                message="Port client not available - circuit breaker check skipped",
            )
        )
    except Exception as e:
        results.append(
            CheckResult(
                name="circuit_breakers.error",
                status="fail",
                message=f"Circuit breaker check failed: {e}",
            )
        )

    return results


if __name__ == "__main__":
    for result in check_circuit_breakers():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
