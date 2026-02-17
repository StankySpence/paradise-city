#!/usr/bin/env python3
"""
Building Health Check - Verify all buildings are importable.

Checks that each building in Paradise City can be imported successfully.

Remediation:
- Attempts to reload failed building modules
- Reports specific import errors for manual fixing
- Cannot auto-fix code issues (just provides diagnostics)
"""

import sys
import time

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

# All buildings in Paradise City (v3 Annexes architecture)
# Command Annex: controltower
# Port Annex: port, customs, immigration, embassy
# Factory Annex: factory, rnd
# QA Annex: testtrack, repairshop
# Commons Annex: memory, museum, locksmith, postal, infrastructure, streetsweeper
# NOTE: academy was deprecated in Sprint 12 - use customs/immigration/embassy instead
BUILDINGS = [
    # Command Annex
    ("controltower", "controltower"),
    # Port Annex (formerly part of academy)
    ("port", "port"),
    ("customs", "customs"),
    ("immigration", "immigration"),
    ("embassy", "embassy"),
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


# Remediation properties
CAN_REMEDIATE = True  # Can attempt reload, but cannot fix code issues


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for building import failures.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="buildings",
        requires_confirmation=False,  # Safe to attempt reload
        estimated_impact="low",
    )

    for name, module_name in BUILDINGS:
        try:
            __import__(module_name)
        except ImportError as e:
            # Check if module was partially loaded (cached failure)
            if module_name in sys.modules:
                plan.actions.append(
                    RemediationAction(
                        action_type="reload_module",
                        target=module_name,
                        description=(
                            f"Reload cached failed import for '{name}' (error: {str(e)[:40]})"
                        ),
                        reversible=True,
                        destructive=False,
                    )
                )
            else:
                # Module truly failed to import - diagnostic only
                plan.actions.append(
                    RemediationAction(
                        action_type="diagnose_import",
                        target=module_name,
                        description=(
                            f"Cannot auto-fix '{name}': {str(e)[:50]} "
                            "(requires manual intervention)"
                        ),
                        reversible=True,
                        destructive=False,
                    )
                )
        except Exception as e:
            plan.actions.append(
                RemediationAction(
                    action_type="diagnose_error",
                    target=module_name,
                    description=(
                        f"Cannot auto-fix '{name}': {type(e).__name__}: {str(e)[:30]} "
                        "(requires manual intervention)"
                    ),
                    reversible=True,
                    destructive=False,
                )
            )

    if plan.actions:
        plan.estimated_impact = "medium"

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for building import failures.

    This primarily attempts to reload modules that may have failed due to
    transient issues. Code-level bugs cannot be auto-fixed.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="buildings",
            status=RemediationStatus.NOT_APPLICABLE,
            message="All buildings import successfully",
        )

    if dry_run:
        return RemediationResult(
            check_name="buildings",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would attempt {len(plan.actions)} remediation(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    diagnostics = []
    details: dict = {"actions": [], "diagnostics": diagnostics}

    for action in plan.actions:
        if action.action_type == "reload_module":
            try:
                module_name = action.target
                # Remove from cache and reimport
                if module_name in sys.modules:
                    del sys.modules[module_name]

                __import__(module_name)
                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "reloaded",
                    }
                )
                succeeded += 1

            except Exception as e:
                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "failed",
                        "error": str(e),
                    }
                )
                failed += 1

        elif action.action_type in ("diagnose_import", "diagnose_error"):
            # These are diagnostic-only - cannot auto-fix
            diagnostics.append(
                {
                    "module": action.target,
                    "issue": action.description,
                    "recommendation": "Check module for syntax errors or missing dependencies",
                }
            )
            failed += 1

    # Determine overall status
    has_reloadable = any(a.action_type == "reload_module" for a in plan.actions)
    diagnostic_only = all(a.action_type.startswith("diagnose") for a in plan.actions)

    if diagnostic_only:
        status = RemediationStatus.PARTIAL
        message = f"Cannot auto-fix {len(diagnostics)} building(s). Manual intervention required."
    elif failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Reloaded {succeeded} building(s) successfully"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Reloaded {succeeded} building(s), {failed} need manual fixing"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to fix {failed} building(s)"

    return RemediationResult(
        check_name="buildings",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )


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
