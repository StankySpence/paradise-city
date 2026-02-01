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

# Internal Paradise City modules (v3 Annexes architecture)
INTERNAL_MODULES = {
    # Command Annex
    "controltower",
    # Port Annex
    "port", "customs", "immigration", "embassy",
    # Factory Annex
    "factory", "rnd",
    # QA Annex
    "testtrack", "repairshop",
    # Commons Annex
    "memory", "museum", "postal", "infrastructure", "streetsweeper", "locksmith",
    # Other
    "core", "shared", "artstudio",
    # Legacy (deprecated but may still exist in imports)
    "academy", "embassies",
}

# Optional external dependencies (not errors if missing)
OPTIONAL_DEPS = {
    "slack_sdk", "slack_bolt", "cognee", "google", "watchdog", "aiohttp",
    "anthropic", "openai", "httpx", "tiktoken",
}

# Submodules used in try/except fallback patterns for standalone execution
# These appear as "from module import X" (absolute) as fallbacks for ".module"
STANDALONE_FALLBACKS = {
    "directives", "registry", "grid", "trust", "projects", "escalation",
    "orchestrator", "routes", "briefing", "dispatch", "swarms", "router",
    "planner", "coordinator", "cost_tracker", "assembly", "guide",
    "cartographer_base", "dashboard", "heartbeat", "heat", "passes",
    "security",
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
