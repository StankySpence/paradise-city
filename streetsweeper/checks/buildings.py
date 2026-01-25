#!/usr/bin/env python3
"""
Building Health Check - Verify all buildings are importable.

Checks that each building in Paradise City can be imported successfully.
"""

import time
from ..sweeper import CheckResult, CheckStatus


# All buildings in Paradise City (v3 Annexes architecture)
# Command Annex: controltower, academy
# Factory Annex: factory, rnd
# QA Annex: testtrack, repairshop
# Commons Annex: memory, museum, locksmith, postal, infrastructure, streetsweeper
BUILDINGS = [
    # Command Annex
    ("controltower", "controltower"),
    ("academy", "academy"),
    # Factory Annex
    ("factory", "factory"),
    ("rnd", "rnd"),  # Unified R&D (absorbed library + lab)
    # QA Annex
    ("testtrack", "testtrack"),
    ("repairshop", "repairshop"),
    # Commons Annex
    ("memory", "memory"),
    ("museum", "museum"),
    ("locksmith", "locksmith"),
    ("postal", "postal"),
    ("infrastructure", "infrastructure"),
    ("streetsweeper", "streetsweeper"),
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
