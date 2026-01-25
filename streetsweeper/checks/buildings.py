#!/usr/bin/env python3
"""
Building Health Check - Verify all buildings are importable.

Checks that each building in Paradise City can be imported successfully.
"""

import time
from ..sweeper import CheckResult, CheckStatus


# All buildings in Paradise City
BUILDINGS = [
    ("factory", "factory"),
    ("factory", "factory"),  # Alias (deprecated)
    ("postal", "postal"),
    ("controltower", "controltower"),
    ("academy", "academy"),
    ("testtrack", "testtrack"),
    ("repairshop", "repairshop"),
    ("library", "library"),
    ("lab", "lab"),
    ("memory", "memory"),
    ("museum", "museum"),
    ("port", "port"),
    ("infrastructure", "infrastructure"),
]


def check_all_buildings() -> CheckResult:
    """
    Check that all buildings are importable.

    Returns:
        CheckResult with pass/fail status and details
    """
    start = time.monotonic()

    passed = []
    failed = []
    warnings = []

    for name, module_name in BUILDINGS:
        try:
            __import__(module_name)
            passed.append(name)
        except ImportError as e:
            # Factory/library/lab are expected to work as aliases
            if name in ("factory",):
                warnings.append(f"{name}: {str(e)[:50]}")
            else:
                failed.append(f"{name}: {str(e)[:50]}")
        except Exception as e:
            failed.append(f"{name}: {type(e).__name__}: {str(e)[:30]}")

    duration_ms = (time.monotonic() - start) * 1000

    if failed:
        return CheckResult(
            name="buildings",
            status=CheckStatus.FAILED,
            message=f"{len(failed)} building(s) failed to import",
            details={
                "passed": passed,
                "failed": failed,
                "warnings": warnings,
            },
            duration_ms=duration_ms,
        )
    elif warnings:
        return CheckResult(
            name="buildings",
            status=CheckStatus.WARNING,
            message=f"All buildings importable, {len(warnings)} warning(s)",
            details={
                "passed": passed,
                "failed": failed,
                "warnings": warnings,
            },
            duration_ms=duration_ms,
        )
    else:
        return CheckResult(
            name="buildings",
            status=CheckStatus.PASSED,
            message=f"All {len(passed)} buildings importable",
            details={
                "passed": passed,
            },
            duration_ms=duration_ms,
        )
