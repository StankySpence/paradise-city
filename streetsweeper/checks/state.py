#!/usr/bin/env python3
"""
State File Check - Verify JSON state files are valid.

Checks that all JSON state files across Paradise City are:
- Valid JSON (no corruption)
- Not empty (unless intentionally empty)
- Reasonable size (not bloated)

Remediation:
- Creates missing state directories
- Initializes empty state files with valid JSON
- Backs up and repairs corrupted JSON files
"""

import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from ..remediation import (
    RemediationAction,
    RemediationPlan,
    RemediationResult,
    RemediationStatus,
)
from ..sweeper import CheckResult, CheckStatus

# State file locations to check
STATE_PATHS = [
    ("registry", "~/.autonomous/paradise-city/controltower/registry.json"),
    ("active_work", "~/.autonomous/paradise-city/controltower/active_work.json"),
    ("tickets", "~/.autonomous/factory/tickets/"),
    ("testtrack_queue", "~/.autonomous/paradise-city/testtrack/queue/"),
    ("repairshop_intake", "~/.autonomous/paradise-city/repairshop/intake/"),
]

# Size thresholds
MAX_SINGLE_FILE_MB = 10
MAX_DIR_FILES = 1000


# Remediation properties
CAN_REMEDIATE = True


def get_remediation_plan() -> RemediationPlan:
    """
    Generate a remediation plan for state file issues.

    Returns:
        RemediationPlan describing what would be fixed
    """
    plan = RemediationPlan(
        check_name="state_files",
        requires_confirmation=True,
        estimated_impact="low",
    )

    for name, path_str in STATE_PATHS:
        path = Path(path_str).expanduser()

        if path.is_file() or path_str.endswith(".json"):
            # Check if file has issues
            if not path.exists():
                # Parent directory might need creation
                if not path.parent.exists():
                    plan.actions.append(
                        RemediationAction(
                            action_type="create_directory",
                            target=str(path.parent),
                            description=f"Create missing directory for {name}",
                            reversible=True,
                            destructive=False,
                        )
                    )
            else:
                # Check for corruption
                try:
                    content = path.read_text()
                    if content.strip():
                        json.loads(content)
                except json.JSONDecodeError:
                    plan.actions.append(
                        RemediationAction(
                            action_type="repair_json",
                            target=str(path),
                            description=f"Backup and reset corrupted {name} file",
                            reversible=True,  # Backup preserved
                            destructive=True,  # Overwrites existing
                        )
                    )
                    plan.estimated_impact = "medium"
        else:
            # Directory
            if not path.exists():
                plan.actions.append(
                    RemediationAction(
                        action_type="create_directory",
                        target=str(path),
                        description=f"Create missing {name} directory",
                        reversible=True,
                        destructive=False,
                    )
                )
            else:
                # Check for corrupted JSON files in directory
                for json_file in list(path.glob("*.json"))[:100]:
                    try:
                        content = json_file.read_text()
                        if content.strip():
                            json.loads(content)
                    except json.JSONDecodeError:
                        plan.actions.append(
                            RemediationAction(
                                action_type="repair_json",
                                target=str(json_file),
                                description=f"Backup and remove corrupted file: {json_file.name}",
                                reversible=True,
                                destructive=True,
                            )
                        )
                        plan.estimated_impact = "medium"

    return plan


def remediate(dry_run: bool = False) -> RemediationResult:
    """
    Execute remediation for state file issues.

    Args:
        dry_run: If True, only report what would be done

    Returns:
        RemediationResult with outcome
    """
    plan = get_remediation_plan()

    if not plan.actions:
        return RemediationResult(
            check_name="state_files",
            status=RemediationStatus.NOT_APPLICABLE,
            message="No state file issues to fix",
        )

    if dry_run:
        return RemediationResult(
            check_name="state_files",
            status=RemediationStatus.SKIPPED,
            message=f"Dry run: would perform {len(plan.actions)} action(s)",
            actions_attempted=0,
            details={"plan": plan.to_dict()},
        )

    # Execute remediation
    succeeded = 0
    failed = 0
    details: dict = {"actions": []}

    for action in plan.actions:
        try:
            if action.action_type == "create_directory":
                path = Path(action.target)
                path.mkdir(parents=True, exist_ok=True)
                details["actions"].append({"action": action.to_dict(), "result": "created"})
                succeeded += 1

            elif action.action_type == "repair_json":
                path = Path(action.target)

                # Create backup with timestamp
                backup_path = path.with_suffix(
                    f".bak.{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
                )
                shutil.copy2(path, backup_path)

                # Initialize with empty JSON
                if path.name == "registry.json":
                    path.write_text("{}")
                elif path.name == "active_work.json":
                    path.write_text(
                        json.dumps({"active": [], "updated_at": datetime.now().isoformat()})
                    )
                else:
                    # For ticket/queue files, just remove the corrupted one
                    path.unlink()

                details["actions"].append(
                    {
                        "action": action.to_dict(),
                        "result": "repaired",
                        "backup": str(backup_path),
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

    if failed == 0:
        status = RemediationStatus.SUCCESS
        message = f"Fixed {succeeded} state file issue(s)"
    elif succeeded > 0:
        status = RemediationStatus.PARTIAL
        message = f"Fixed {succeeded} issue(s), {failed} failed"
    else:
        status = RemediationStatus.FAILED
        message = f"Failed to fix {failed} issue(s)"

    return RemediationResult(
        check_name="state_files",
        status=status,
        message=message,
        actions_attempted=len(plan.actions),
        actions_succeeded=succeeded,
        actions_failed=failed,
        details=details,
    )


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
