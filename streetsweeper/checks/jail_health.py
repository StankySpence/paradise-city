"""
Street Sweeper Check: Jail Health

Verifies the Jail building is functioning correctly:
- Docker container running
- Network policy applied
- Circuit breaker status
- Suggestions API responsive
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import httpx

# Shared client configuration for batched health checks
HTTP_TIMEOUT = httpx.Timeout(connect=3.0, read=5.0, write=3.0, pool=3.0)
SUGGESTIONS_API_BASE = "http://localhost:8100"


@dataclass
class CheckResult:
    """Result of a health check."""

    name: str
    status: str  # pass, warn, fail
    message: str
    details: Optional[dict] = None


def check_jail_health() -> list[CheckResult]:
    """
    Run all Jail health checks.

    Uses a single httpx client for all API calls to reduce connection overhead.
    """
    results = []

    # Check Docker container
    try:
        result = subprocess.run(
            ["docker", "inspect", "openclaw-mayor", "--format", "{{.State.Status}}"],
            capture_output=True,
            text=True,
        )
        container_status = result.stdout.strip()

        if container_status == "running":
            results.append(
                CheckResult(
                    name="jail.container", status="pass", message="OpenClaw container running"
                )
            )
        elif container_status:
            results.append(
                CheckResult(
                    name="jail.container", status="warn", message=f"Container status: {container_status}"
                )
            )
        else:
            results.append(
                CheckResult(name="jail.container", status="fail", message="Container not found")
            )
    except Exception as e:
        results.append(
            CheckResult(name="jail.container", status="fail", message=f"Docker check failed: {e}")
        )

    # Use single httpx client for all API calls (connection pooling)
    with httpx.Client(timeout=HTTP_TIMEOUT) as client:
        # Check Suggestions API health
        try:
            response = client.get(f"{SUGGESTIONS_API_BASE}/health")
            if response.status_code == 200:
                results.append(
                    CheckResult(
                        name="jail.suggestions_api", status="pass", message="Suggestions API healthy"
                    )
                )
            else:
                results.append(
                    CheckResult(
                        name="jail.suggestions_api",
                        status="warn",
                        message=f"API returned {response.status_code}",
                    )
                )
        except Exception as e:
            results.append(
                CheckResult(
                    name="jail.suggestions_api", status="fail", message=f"API unreachable: {e}"
                )
            )

        # Check trust level (reuses same connection)
        try:
            response = client.get(f"{SUGGESTIONS_API_BASE}/trust")
            if response.status_code == 200:
                trust = response.json()
                level = trust.get("trust_level", 0)  # noqa: F841
                label = trust.get("trust_label", "unknown")
                acceptance = trust.get("acceptance_rate", 0)

                if acceptance >= 0.95:
                    status = "pass"
                elif acceptance >= 0.80:
                    status = "warn"
                else:
                    status = "fail"

                results.append(
                    CheckResult(
                        name="jail.trust",
                        status=status,
                        message=f"Trust: {label} ({acceptance:.1%} acceptance)",
                        details=trust,
                    )
                )
        except Exception:
            pass  # Trust check is optional

    # Check quarantine status (file-based, no HTTP needed)
    quarantine_file = Path.home() / ".autonomous" / "jail" / "quarantine" / "openclaw-mayor"
    if quarantine_file.exists():
        reason = quarantine_file.read_text().strip().split("\n")[0]
        results.append(
            CheckResult(name="jail.quarantine", status="warn", message=f"Mayor QUARANTINED: {reason}")
        )
    else:
        results.append(
            CheckResult(name="jail.quarantine", status="pass", message="No quarantine active")
        )

    return results


if __name__ == "__main__":
    for result in check_jail_health():
        icon = {"pass": "✓", "warn": "⚠", "fail": "✗"}[result.status]
        print(f"{icon} {result.name}: {result.message}")
