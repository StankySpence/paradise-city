#!/usr/bin/env python3
"""
Deep Analysis Check - Advanced code quality and security checks.

Performs:
1. Circular import detection across all buildings
2. Dead code detection (unused functions/classes)
3. Credential leak scan (regex for API keys, tokens)
4. Dependency freshness check (deprecated API usage)
"""

from __future__ import annotations

import ast
import re
import time
from collections import defaultdict
from pathlib import Path

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

PARADISE_ROOT = Path(__file__).parent.parent.parent

# Credential patterns (regex for common secrets)
CREDENTIAL_PATTERNS = [
    (r'(?i)api[_-]?key\s*=\s*["\']([a-zA-Z0-9_\-]{20,})["\']', "API Key"),
    (r'(?i)secret[_-]?key\s*=\s*["\']([a-zA-Z0-9_\-]{20,})["\']', "Secret Key"),
    (r'(?i)password\s*=\s*["\']([^"\']{8,})["\']', "Hardcoded Password"),
    (r'(?i)token\s*=\s*["\']([a-zA-Z0-9_\-\.]{20,})["\']', "Auth Token"),
    (r"(?i)bearer\s+([a-zA-Z0-9_\-\.]{20,})", "Bearer Token"),
    (r"sk-[a-zA-Z0-9]{32,}", "OpenAI API Key"),
    (r"xox[baprs]-[0-9]{10,13}-[0-9]{10,13}-[a-zA-Z0-9]{24,}", "Slack Token"),
    (r"ghp_[a-zA-Z0-9]{36,}", "GitHub Personal Access Token"),
    (r"AIza[0-9A-Za-z_\-]{35}", "Google API Key"),
    (r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
]

# Deprecated APIs in common libraries
DEPRECATED_APIS = {
    "anthropic": [
        ("completion", "Use messages API instead"),
        ("complete", "Use messages API instead"),
    ],
    "openai": [
        ("Completion.create", "Use ChatCompletion.create instead"),
        ("Engine.list", "Deprecated - use Model.list"),
    ],
    "slack_sdk": [
        ("WebClient.files_upload", "Use files_upload_v2"),
    ],
}

# Known internal buildings
INTERNAL_MODULES = {
    "controltower",
    "port",
    "customs",
    "immigration",
    "embassy",
    "factory",
    "rnd",
    "testtrack",
    "repairshop",
    "memory",
    "museum",
    "locksmith",
    "postal",
    "infrastructure",
    "streetsweeper",
    "core",
    "shared",
    "artstudio",
}


# Remediation properties
CAN_REMEDIATE = False  # Deep analysis findings require human review


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for deep analysis findings.

    Deep analysis findings require human review and decision-making.
    This returns a plan describing the findings but does not auto-fix.

    Returns:
        RemediationPlan describing findings that need manual review
    """
    plan = RemediationPlan(
        check_name="deep_analysis",
        requires_confirmation=True,
        estimated_impact="high",
    )

    try:
        # Run analysis to collect findings
        results = {
            "circular_imports": check_circular_imports(),
            "dead_code": check_dead_code(),
            "credential_leaks": check_credential_leaks(),
            "deprecated_apis": check_deprecated_apis(),
        }

        # Add manual review actions for each category with findings
        for category, result in results.items():
            if result.status in (CheckStatus.WARNING, CheckStatus.FAILED):
                details = result.details or {}

                if category == "circular_imports":
                    cycles = details.get("cycles", [])
                    if cycles:
                        plan.actions.append(
                            RemediationAction(
                                action_type="manual_review",
                                target=category,
                                description=f"Review {len(cycles)} circular import chain(s) - manual refactoring required",
                                reversible=False,
                                destructive=False,
                            )
                        )

                elif category == "dead_code":
                    unused = details.get("unused", [])
                    if unused:
                        plan.actions.append(
                            RemediationAction(
                                action_type="manual_review",
                                target=category,
                                description=f"Review {len(unused)} potentially unused definition(s) - verify before removal",
                                reversible=False,
                                destructive=False,
                            )
                        )

                elif category == "credential_leaks":
                    findings = details.get("findings", [])
                    if findings:
                        plan.actions.append(
                            RemediationAction(
                                action_type="manual_review",
                                target=category,
                                description=f"SECURITY: Review {len(findings)} potential credential leak(s) - immediate action required",
                                reversible=False,
                                destructive=False,
                            )
                        )

                elif category == "deprecated_apis":
                    findings = details.get("findings", [])
                    if findings:
                        plan.actions.append(
                            RemediationAction(
                                action_type="manual_review",
                                target=category,
                                description=f"Review {len(findings)} deprecated API usage(s) - migration recommended",
                                reversible=False,
                                destructive=False,
                            )
                        )

    except Exception as e:
        plan.actions.append(
            RemediationAction(
                action_type="error",
                target="deep_analysis",
                description=f"Failed to analyze: {e}",
                reversible=False,
                destructive=False,
            )
        )

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for deep analysis findings.

    Deep analysis findings require manual review and cannot be auto-fixed.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult indicating manual review is required
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="deep_analysis",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No deep analysis findings to review",
        )

    # Deep analysis always requires manual review
    return RemediationResult(
        check_name="deep_analysis",
        status=RemediationStatus.SKIPPED,
        message=f"Manual review required for {len(plan.actions)} finding(s) - see plan details",
        actions_attempted=0,
        details={"plan": plan.to_dict()},
    )


def run_deep_analysis() -> dict:
    """
    Run all deep analysis checks and return aggregated results.

    Returns:
        Dictionary with results from all deep checks
    """
    start = time.monotonic()

    results = {
        "circular_imports": check_circular_imports(),
        "dead_code": check_dead_code(),
        "credential_leaks": check_credential_leaks(),
        "deprecated_apis": check_deprecated_apis(),
    }

    duration_ms = (time.monotonic() - start) * 1000

    # Aggregate status
    has_failures = any(r.status == CheckStatus.FAILED for r in results.values())
    has_warnings = any(r.status == CheckStatus.WARNING for r in results.values())

    if has_failures:
        overall_status = CheckStatus.FAILED
        overall_message = "Deep analysis found critical issues"
    elif has_warnings:
        overall_status = CheckStatus.WARNING
        overall_message = "Deep analysis found warnings"
    else:
        overall_status = CheckStatus.PASSED
        overall_message = "Deep analysis completed - no issues"

    # Create aggregated result
    aggregated = CheckResult(
        name="deep_analysis",
        status=overall_status,
        message=overall_message,
        details={
            "circular_imports": results["circular_imports"].to_dict(),
            "dead_code": results["dead_code"].to_dict(),
            "credential_leaks": results["credential_leaks"].to_dict(),
            "deprecated_apis": results["deprecated_apis"].to_dict(),
        },
        duration_ms=duration_ms,
    )

    return {
        "aggregated": aggregated,
        "individual": results,
    }


def check_circular_imports() -> CheckResult:
    """
    Detect circular import chains across all buildings.

    Algorithm:
    1. Parse all Python files and extract import statements
    2. Build a directed graph of module dependencies
    3. Use DFS to detect cycles

    Returns:
        CheckResult with details of any circular import chains
    """
    start = time.monotonic()

    # Build import graph
    import_graph = defaultdict(set)
    checked_files = 0

    for py_file in PARADISE_ROOT.rglob("*.py"):
        # Skip tests, venv, cache
        if any(
            skip in str(py_file)
            for skip in ["__pycache__", "venv", ".venv", "test_", "tests/", ".archive/"]
        ):
            continue

        try:
            content = py_file.read_text()
            tree = ast.parse(content)
            checked_files += 1

            # Determine current module name
            rel_path = py_file.relative_to(PARADISE_ROOT)
            if py_file.name == "__init__.py":
                module_parts = list(rel_path.parent.parts)
            else:
                module_parts = list(rel_path.parent.parts) + [py_file.stem]

            current_module = ".".join(module_parts) if module_parts else py_file.stem

            # Extract imports
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_level = alias.name.split(".")[0]
                        if top_level in INTERNAL_MODULES:
                            import_graph[current_module].add(alias.name)

                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        top_level = node.module.split(".")[0]
                        if top_level in INTERNAL_MODULES:
                            import_graph[current_module].add(node.module)

        except (SyntaxError, Exception):
            continue  # Skip unparseable files

    # Detect cycles using DFS
    cycles = []
    visited = set()
    rec_stack = set()

    def dfs(node: str, path: list[str]) -> None:
        visited.add(node)
        rec_stack.add(node)
        path.append(node)

        for neighbor in import_graph.get(node, []):
            if neighbor not in visited:
                dfs(neighbor, path.copy())
            elif neighbor in rec_stack:
                # Found a cycle
                cycle_start = path.index(neighbor)
                cycle = path[cycle_start:] + [neighbor]
                if cycle not in cycles:
                    cycles.append(cycle)

        rec_stack.discard(node)

    for module in import_graph:
        if module not in visited:
            dfs(module, [])

    duration_ms = (time.monotonic() - start) * 1000

    if cycles:
        return CheckResult(
            name="circular_imports",
            status=CheckStatus.WARNING,
            message=f"Found {len(cycles)} circular import chain(s)",
            details={
                "checked_files": checked_files,
                "cycles": [" -> ".join(cycle) for cycle in cycles[:10]],  # Limit output
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="circular_imports",
        status=CheckStatus.PASSED,
        message=f"No circular imports detected across {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )


def check_dead_code() -> CheckResult:
    """
    Detect unused functions and classes.

    Algorithm:
    1. Extract all function/class definitions
    2. Search for references to each name across all files
    3. Report definitions with zero references (excluding __main__, test files, CLI entry points)

    Returns:
        CheckResult with list of potentially unused code
    """
    start = time.monotonic()

    definitions = {}  # {name: (file, lineno, type)}
    references = defaultdict(int)  # {name: count}
    checked_files = 0

    # Extract definitions and count references
    for py_file in PARADISE_ROOT.rglob("*.py"):
        # Skip tests, venv, cache
        if any(
            skip in str(py_file)
            for skip in ["__pycache__", "venv", ".venv", "test_", "tests/", ".archive/"]
        ):
            continue

        try:
            content = py_file.read_text()
            tree = ast.parse(content)
            checked_files += 1

            # Extract definitions
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # Skip private functions, dunder methods, and common entry points
                    if not node.name.startswith("_") and node.name not in ("main", "run", "cli"):
                        key = f"{py_file.name}:{node.name}"
                        definitions[key] = (
                            str(py_file.relative_to(PARADISE_ROOT)),
                            node.lineno,
                            "function",
                        )

                elif isinstance(node, ast.ClassDef):
                    # Skip private classes
                    if not node.name.startswith("_"):
                        key = f"{py_file.name}:{node.name}"
                        definitions[key] = (
                            str(py_file.relative_to(PARADISE_ROOT)),
                            node.lineno,
                            "class",
                        )

            # Count references (simple string search - not 100% accurate but fast)
            for key in definitions.keys():
                name = key.split(":")[1]
                # Don't count definition file itself
                if key.startswith(py_file.name):
                    continue
                # Count occurrences
                references[key] += content.count(name)

        except (SyntaxError, Exception):
            continue

    # Find definitions with zero references
    unused = []
    for key, (file_path, lineno, def_type) in definitions.items():
        if references[key] == 0:
            unused.append(f"{file_path}:{lineno} - {def_type} {key.split(':')[1]}")

    duration_ms = (time.monotonic() - start) * 1000

    if unused:
        return CheckResult(
            name="dead_code",
            status=CheckStatus.WARNING,
            message=f"Found {len(unused)} potentially unused definition(s)",
            details={
                "checked_files": checked_files,
                "unused": unused[:30],  # Limit output
                "note": "May include false positives (dynamic imports, decorators, etc.)",
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="dead_code",
        status=CheckStatus.PASSED,
        message=f"No obviously unused code detected across {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )


def check_credential_leaks() -> CheckResult:
    """
    Scan for hardcoded credentials, API keys, and tokens.

    Uses regex patterns to detect common secret formats.

    Returns:
        CheckResult with FAILED status if any credentials found
    """
    start = time.monotonic()

    findings = []
    checked_files = 0

    for py_file in PARADISE_ROOT.rglob("*.py"):
        # Skip tests, venv, cache, but DO check all code
        if any(skip in str(py_file) for skip in ["__pycache__", "venv", ".venv", ".archive/"]):
            continue

        try:
            content = py_file.read_text()
            checked_files += 1

            for pattern, secret_type in CREDENTIAL_PATTERNS:
                for match in re.finditer(pattern, content):
                    lineno = content[: match.start()].count("\n") + 1
                    findings.append(
                        {
                            "file": str(py_file.relative_to(PARADISE_ROOT)),
                            "line": lineno,
                            "type": secret_type,
                            "preview": content[match.start() : match.end()][:50],  # First 50 chars
                        }
                    )

        except Exception:
            continue

    duration_ms = (time.monotonic() - start) * 1000

    if findings:
        return CheckResult(
            name="credential_leaks",
            status=CheckStatus.FAILED,
            message=f"SECURITY: Found {len(findings)} potential credential leak(s)",
            details={
                "checked_files": checked_files,
                "findings": findings[:20],  # Limit output
                "action_required": "Review and remove hardcoded credentials immediately",
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="credential_leaks",
        status=CheckStatus.PASSED,
        message=f"No credential leaks detected across {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )


def check_deprecated_apis() -> CheckResult:
    """
    Detect usage of deprecated APIs in common libraries.

    Checks for known deprecated functions/methods based on DEPRECATED_APIS mapping.

    Returns:
        CheckResult with warnings if deprecated APIs are used
    """
    start = time.monotonic()

    findings = []
    checked_files = 0

    for py_file in PARADISE_ROOT.rglob("*.py"):
        # Skip tests, venv, cache
        if any(skip in str(py_file) for skip in ["__pycache__", "venv", ".venv", ".archive/"]):
            continue

        try:
            content = py_file.read_text()
            checked_files += 1

            # Check for each deprecated API
            for library, deprecated_list in DEPRECATED_APIS.items():
                for deprecated_api, replacement in deprecated_list:
                    # Simple string search (not AST-based for speed)
                    if deprecated_api in content:
                        # Find line numbers
                        for lineno, line in enumerate(content.splitlines(), 1):
                            if deprecated_api in line:
                                findings.append(
                                    {
                                        "file": str(py_file.relative_to(PARADISE_ROOT)),
                                        "line": lineno,
                                        "library": library,
                                        "deprecated": deprecated_api,
                                        "replacement": replacement,
                                    }
                                )

        except Exception:
            continue

    duration_ms = (time.monotonic() - start) * 1000

    if findings:
        return CheckResult(
            name="deprecated_apis",
            status=CheckStatus.WARNING,
            message=f"Found {len(findings)} usage(s) of deprecated APIs",
            details={
                "checked_files": checked_files,
                "findings": findings[:20],  # Limit output
            },
            duration_ms=duration_ms,
        )

    return CheckResult(
        name="deprecated_apis",
        status=CheckStatus.PASSED,
        message=f"No deprecated API usage detected across {checked_files} files",
        details={"checked_files": checked_files},
        duration_ms=duration_ms,
    )
