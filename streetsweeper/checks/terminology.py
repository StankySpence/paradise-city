#!/usr/bin/env python3
"""
Terminology Check - Ensure factory terminology is used, not kitchen.

Catches deprecated terms: chef, kitchen, grill, saucier, etc.
"""

import re
import time
from pathlib import Path

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

PARADISE_ROOT = Path(__file__).parent.parent.parent

# Deprecated kitchen terms -> factory replacements
DEPRECATED_TERMS = {
    "head_chef": "supervisor",
    "sous_chef": "coordinator",
    "line_cook": "worker",
    "saucier": "researcher",
    "grill": "builder",
    "dishwasher": "verifier",
    "expeditor": "dispatcher",
    "garde_manger": "prep_worker",
    "pastry": "integrator",
}

# Files to skip (they document the mapping intentionally)
SKIP_FILES = {
    "terminology.py",  # This file
    "ARCHITECTURE_PLAN.md",
    "CLAUDE.md",
    "kitchen.py",  # Legacy file being renamed
}


# Remediation properties
# Terminology fixes require human judgment - cannot auto-remediate
CAN_REMEDIATE = False


def check_terminology() -> CheckResult:
    """
    Check for deprecated kitchen terminology.

    Returns:
        CheckResult with any violations found
    """
    start = time.monotonic()

    violations = []
    checked_files = 0

    for py_file in PARADISE_ROOT.rglob("*.py"):
        if any(skip in str(py_file) for skip in ["__pycache__", "venv", ".venv"]):
            continue
        if py_file.name in SKIP_FILES:
            continue

        try:
            content = py_file.read_text()
            checked_files += 1

            for old_term, new_term in DEPRECATED_TERMS.items():
                # Look for the term in strings or identifiers (case insensitive)
                pattern = rf"\b{old_term}\b"
                matches = list(re.finditer(pattern, content, re.IGNORECASE))

                for match in matches:
                    # Skip if it's in a comment explaining the deprecation
                    line_start = content.rfind("\n", 0, match.start()) + 1
                    line_end = content.find("\n", match.end())
                    line = content[line_start : line_end if line_end != -1 else len(content)]

                    # Skip if it's documenting the change
                    if "deprecated" in line.lower() or "was:" in line.lower() or "->" in line:
                        continue

                    # Find line number
                    line_num = content[: match.start()].count("\n") + 1
                    violations.append(
                        f"{py_file.name}:{line_num} - '{old_term}' should be '{new_term}'"
                    )
        except Exception:
            continue

    duration_ms = (time.monotonic() - start) * 1000

    if violations:
        return CheckResult(
            name="terminology",
            status=CheckStatus.WARNING,
            message=f"{len(violations)} deprecated term(s) found",
            details={
                "checked_files": checked_files,
                "violations": violations[:20],
                "term_mapping": DEPRECATED_TERMS,
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="terminology",
        status=CheckStatus.PASSED,
        message=f"No deprecated terms in {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for terminology issues.

    Note: Terminology fixes require human judgment and cannot be auto-fixed.
    This plan will list findings for manual review.

    Returns:
        RemediationPlan describing what needs manual review
    """
    plan = RemediationPlan(
        check_name="terminology",
        requires_confirmation=True,
        estimated_impact="low",
    )

    violations = []
    for py_file in PARADISE_ROOT.rglob("*.py"):
        if any(skip in str(py_file) for skip in ["__pycache__", "venv", ".venv"]):
            continue
        if py_file.name in SKIP_FILES:
            continue

        try:
            content = py_file.read_text()

            for old_term, new_term in DEPRECATED_TERMS.items():
                pattern = rf"\b{old_term}\b"
                matches = list(re.finditer(pattern, content, re.IGNORECASE))

                for match in matches:
                    # Skip if it's in a comment explaining the deprecation
                    line_start = content.rfind("\n", 0, match.start()) + 1
                    line_end = content.find("\n", match.end())
                    line = content[line_start : line_end if line_end != -1 else len(content)]

                    if "deprecated" in line.lower() or "was:" in line.lower() or "->" in line:
                        continue

                    line_num = content[: match.start()].count("\n") + 1
                    violations.append(
                        {
                            "file": str(py_file),
                            "line": line_num,
                            "old_term": old_term,
                            "new_term": new_term,
                        }
                    )

        except Exception:
            continue

    # Create actions for each violation (for manual review)
    for v in violations:
        plan.actions.append(
            RemediationAction(
                action_type="manual_terminology_fix",
                target=f"{Path(v['file']).name}:{v['line']}",
                description=f"Review '{v['old_term']}' -> '{v['new_term']}' at {Path(v['file']).name}:{v['line']}",
                reversible=True,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for terminology issues.

    Note: Terminology fixes cannot be automated - they require human review
    to ensure context-appropriate replacements.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult indicating manual action required
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="terminology",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No terminology issues found",
        )

    # Even in non-dry-run mode, we cannot auto-fix terminology
    # Return a result that indicates manual review is needed
    return RemediationResult(
        check_name="terminology",
        status=RemediationStatus.SKIPPED,
        message=f"Manual review required: {len(plan.actions)} terminology issue(s) need human judgment",
        actions_attempted=len(plan.actions),
        actions_succeeded=0,
        actions_failed=0,
        details={
            "plan": plan.to_dict(),
            "reason": "Terminology fixes require human review to ensure context-appropriate replacements",
        },
    )
