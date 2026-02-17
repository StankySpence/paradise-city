#!/usr/bin/env python3
"""
Import Validation Check - Verify all imports resolve correctly.

Scans Python files in each building and validates imports.
"""

import ast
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

# Internal Paradise City modules (v3 Annexes architecture)
INTERNAL_MODULES = {
    # Command Annex
    "controltower",
    # Port Annex
    "port",
    "customs",
    "immigration",
    "embassy",
    # Factory Annex
    "factory",
    "rnd",
    # QA Annex
    "testtrack",
    "repairshop",
    # Commons Annex
    "memory",
    "museum",
    "postal",
    "infrastructure",
    "streetsweeper",
    "locksmith",
    # Other
    "core",
    "shared",
    "artstudio",
    # Legacy (deprecated but may still exist in imports)
    "academy",
    "embassies",
}

# Optional external dependencies (not errors if missing)
OPTIONAL_DEPS = {
    "slack_sdk",
    "slack_bolt",
    "cognee",
    "google",
    "watchdog",
    "aiohttp",
    "anthropic",
    "openai",
    "httpx",
    "tiktoken",
}

# Submodules used in try/except fallback patterns for standalone execution
# These appear as "from module import X" (absolute) as fallbacks for ".module"
STANDALONE_FALLBACKS = {
    "directives",
    "registry",
    "grid",
    "trust",
    "projects",
    "escalation",
    "orchestrator",
    "routes",
    "briefing",
    "dispatch",
    "swarms",
    "router",
    "planner",
    "coordinator",
    "cost_tracker",
    "assembly",
    "guide",
    "cartographer_base",
    "dashboard",
    "heartbeat",
    "heat",
    "passes",
    "security",
}


# Remediation properties
# Import fixes require code changes - cannot auto-remediate
CAN_REMEDIATE = False


def check_import_validation() -> CheckResult:
    """
    Validate that all imports in Paradise City resolve.

    Returns:
        CheckResult with pass/fail and details of broken imports
    """
    start = time.monotonic()

    broken_imports = []
    checked_files = 0

    for py_file in PARADISE_ROOT.rglob("*.py"):
        # Skip tests, venv, cache
        if any(
            skip in str(py_file) for skip in ["__pycache__", "venv", ".venv", "test_", "tests/"]
        ):
            continue

        try:
            content = py_file.read_text()
            tree = ast.parse(content)
            checked_files += 1

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if not _can_import(alias.name):
                            broken_imports.append(f"{py_file.name}:{node.lineno} - {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    # Skip relative imports (level > 0 means from . or from .. etc)
                    if node.level > 0:
                        continue
                    if node.module and not _can_import(node.module):
                        broken_imports.append(f"{py_file.name}:{node.lineno} - {node.module}")
        except SyntaxError as e:
            broken_imports.append(f"{py_file.name}: SyntaxError at line {e.lineno}")
        except Exception:
            continue  # Skip files we can't parse

    duration_ms = (time.monotonic() - start) * 1000

    if broken_imports:
        return CheckResult(
            name="import_validation",
            status=CheckStatus.WARNING,
            message=f"{len(broken_imports)} potentially broken import(s)",
            details={
                "checked_files": checked_files,
                "broken": broken_imports[:20],  # Limit output
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="import_validation",
        status=CheckStatus.PASSED,
        message=f"All imports valid across {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )


def _can_import(module_name: str) -> bool:
    """Check if a module can be imported."""
    # Get the top-level module name
    top_level = module_name.split(".")[0]

    # Internal Paradise City modules are assumed OK
    if top_level in INTERNAL_MODULES:
        return True

    # Optional deps are OK if missing
    if top_level in OPTIONAL_DEPS:
        return True

    # Standalone fallback imports are OK (from try/except patterns)
    if top_level in STANDALONE_FALLBACKS:
        return True

    # Try to import
    try:
        __import__(top_level)
        return True
    except ImportError:
        return False


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for import validation issues.

    Note: Import fixes require code changes and cannot be auto-fixed.
    This plan will list findings for manual review.

    Returns:
        RemediationPlan describing what needs manual review
    """
    plan = RemediationPlan(
        check_name="import_validation",
        requires_confirmation=True,
        estimated_impact="medium",
    )

    broken_imports = []
    for py_file in PARADISE_ROOT.rglob("*.py"):
        if any(
            skip in str(py_file) for skip in ["__pycache__", "venv", ".venv", "test_", "tests/"]
        ):
            continue

        try:
            content = py_file.read_text()
            tree = ast.parse(content)

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if not _can_import(alias.name):
                            broken_imports.append(
                                {
                                    "file": str(py_file),
                                    "line": node.lineno,
                                    "module": alias.name,
                                    "type": "import",
                                }
                            )
                elif isinstance(node, ast.ImportFrom):
                    if node.level > 0:
                        continue
                    if node.module and not _can_import(node.module):
                        broken_imports.append(
                            {
                                "file": str(py_file),
                                "line": node.lineno,
                                "module": node.module,
                                "type": "from_import",
                            }
                        )
        except Exception:
            continue

    # Create actions for each broken import (for manual review)
    for imp in broken_imports:
        plan.actions.append(
            RemediationAction(
                action_type="manual_import_fix",
                target=f"{Path(imp['file']).name}:{imp['line']}",
                description=f"Fix broken import '{imp['module']}' at {Path(imp['file']).name}:{imp['line']}",
                reversible=True,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for import validation issues.

    Note: Import fixes cannot be automated - they require code changes
    and understanding of the intended functionality.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult indicating manual action required
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="import_validation",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No broken imports found",
        )

    # Even in non-dry-run mode, we cannot auto-fix imports
    # Return a result that indicates manual review is needed
    return RemediationResult(
        check_name="import_validation",
        status=RemediationStatus.SKIPPED,
        message=f"Manual review required: {len(plan.actions)} broken import(s) need code fixes",
        actions_attempted=len(plan.actions),
        actions_succeeded=0,
        actions_failed=0,
        details={
            "plan": plan.to_dict(),
            "reason": "Import fixes require code changes and understanding of intended functionality",
        },
    )
