#!/usr/bin/env python3
"""
State File Check - Verify JSON state files are valid.

Checks that all JSON state files across Paradise City are:
- Valid JSON (no corruption)
- Not empty (unless intentionally empty)
- Reasonable size (not bloated)
"""

import json
import time
from pathlib import Path
from ..sweeper import CheckResult, CheckStatus


# State file locations to check
STATE_PATHS = [
    ("registry", "~/.autonomous/paradise-city/controltower/registry.json"),
    ("active_work", "~/.autonomous/paradise-city/controltower/active_work.json"),
    ("tickets", "~/.autonomous/kitchen/tickets/"),
    ("testtrack_queue", "~/.autonomous/paradise-city/testtrack/queue/"),
    ("repairshop_intake", "~/.autonomous/paradise-city/repairshop/intake/"),
]

# Size thresholds
MAX_SINGLE_FILE_MB = 10
MAX_DIR_FILES = 1000


def check_state_files() -> CheckResult:
    """
    Check state file integrity.

    Returns:
        CheckResult with pass/fail status and details
    """
    start = time.monotonic()

    valid = []
    invalid = []
    warnings = []

    for name, path_str in STATE_PATHS:
        path = Path(path_str).expanduser()

        if not path.exists():
            # Not existing is fine - system hasn't created it yet
            valid.append(f"{name}: not created yet")
            continue

        if path.is_file():
            result = _check_json_file(path, name)
            if result.startswith("OK"):
                valid.append(result)
            elif result.startswith("WARN"):
                warnings.append(result)
            else:
                invalid.append(result)
        elif path.is_dir():
            result = _check_json_directory(path, name)
            if result.startswith("OK"):
                valid.append(result)
            elif result.startswith("WARN"):
                warnings.append(result)
            else:
                invalid.append(result)

    duration_ms = (time.monotonic() - start) * 1000

    if invalid:
        return CheckResult(
            name="state_files",
            status=CheckStatus.FAILED,
            message=f"{len(invalid)} state file(s) invalid",
            details={
                "valid": valid,
                "invalid": invalid,
                "warnings": warnings,
            },
            duration_ms=duration_ms,
        )
    elif warnings:
        return CheckResult(
            name="state_files",
            status=CheckStatus.WARNING,
            message=f"State files valid, {len(warnings)} warning(s)",
            details={
                "valid": valid,
                "warnings": warnings,
            },
            duration_ms=duration_ms,
        )
    else:
        return CheckResult(
            name="state_files",
            status=CheckStatus.PASSED,
            message=f"All {len(valid)} state locations valid",
            details={
                "valid": valid,
            },
            duration_ms=duration_ms,
        )


def _check_json_file(path: Path, name: str) -> str:
    """Check a single JSON file."""
    try:
        size_mb = path.stat().st_size / (1024 * 1024)

        if size_mb > MAX_SINGLE_FILE_MB:
            return f"WARN: {name} - file too large ({size_mb:.1f}MB)"

        content = path.read_text()
        if not content.strip():
            return f"WARN: {name} - empty file"

        json.loads(content)
        return f"OK: {name} ({size_mb:.2f}MB)"

    except json.JSONDecodeError as e:
        return f"ERROR: {name} - invalid JSON: {e.msg}"
    except Exception as e:
        return f"ERROR: {name} - {type(e).__name__}: {str(e)[:30]}"


def _check_json_directory(path: Path, name: str) -> str:
    """Check all JSON files in a directory."""
    json_files = list(path.glob("*.json"))

    if len(json_files) > MAX_DIR_FILES:
        return f"WARN: {name} - too many files ({len(json_files)})"

    errors = []
    for json_file in json_files[:100]:  # Check first 100 max
        try:
            content = json_file.read_text()
            if content.strip():
                json.loads(content)
        except json.JSONDecodeError:
            errors.append(json_file.name)

    if errors:
        return f"ERROR: {name} - {len(errors)} invalid files: {', '.join(errors[:3])}"

    return f"OK: {name} ({len(json_files)} files)"
