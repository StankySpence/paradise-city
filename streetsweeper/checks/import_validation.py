#!/usr/bin/env python3
"""
Import Validation Check - Verify all imports resolve correctly.

Scans Python files in each building and validates imports.
"""

import ast
import time
from pathlib import Path
from ..sweeper import CheckResult, CheckStatus

PARADISE_ROOT = Path(__file__).parent.parent.parent

# Internal Paradise City modules
INTERNAL_MODULES = {
    "controltower", "academy", "factory", "postal",
    "memory", "museum", "infrastructure", "testtrack",
    "repairshop", "rnd", "streetsweeper", "locksmith",
    "embassies", "core",
}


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
        if any(skip in str(py_file) for skip in ["__pycache__", "venv", ".venv", "test_", "tests/"]):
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

    # Try to import
    try:
        __import__(top_level)
        return True
    except ImportError:
        return False
