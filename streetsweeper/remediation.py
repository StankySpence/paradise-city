#!/usr/bin/env python3
"""
Street Sweeper Remediation - Base classes for fixing detected issues.

Provides a framework for safe, optional remediation of issues detected
during health sweeps.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional


class RemediationStatus(Enum):
    """Status of a remediation attempt."""

    SUCCESS = "success"
    PARTIAL = "partial"  # Some items fixed, some failed
    FAILED = "failed"
    SKIPPED = "skipped"  # User chose not to remediate
    NOT_APPLICABLE = "not_applicable"  # Nothing to remediate


@dataclass
class RemediationAction:
    """A single remediation action to be taken."""

    action_type: str  # e.g., "delete_orphan", "create_directory", "reset_budget"
    target: str  # What will be affected
    description: str  # Human-readable description
    reversible: bool = True  # Can this be undone?
    destructive: bool = False  # Does this delete data?

    def to_dict(self) -> dict:
        return {
            "action_type": self.action_type,
            "target": self.target,
            "description": self.description,
            "reversible": self.reversible,
            "destructive": self.destructive,
        }


@dataclass
class RemediationPlan:
    """A plan of actions to remediate an issue."""

    check_name: str
    actions: list[RemediationAction] = field(default_factory=list)
    requires_confirmation: bool = True  # Needs user approval
    estimated_impact: str = "low"  # low, medium, high

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "actions": [a.to_dict() for a in self.actions],
            "requires_confirmation": self.requires_confirmation,
            "estimated_impact": self.estimated_impact,
            "action_count": len(self.actions),
        }

    @property
    def has_destructive_actions(self) -> bool:
        return any(a.destructive for a in self.actions)

    def describe(self) -> str:
        """Generate human-readable description of the plan."""
        if not self.actions:
            return f"No remediation actions needed for {self.check_name}"

        lines = [f"Remediation plan for {self.check_name}:"]
        lines.append(f"  Impact: {self.estimated_impact}")
        lines.append(f"  Actions ({len(self.actions)}):")

        for i, action in enumerate(self.actions, 1):
            marker = "[!]" if action.destructive else "[*]"
            lines.append(f"    {i}. {marker} {action.description}")

        if self.has_destructive_actions:
            lines.append("\n  WARNING: Plan includes destructive actions marked with [!]")

        return "\n".join(lines)


@dataclass
class RemediationResult:
    """Result of executing a remediation plan."""

    check_name: str
    status: RemediationStatus
    message: str
    actions_attempted: int = 0
    actions_succeeded: int = 0
    actions_failed: int = 0
    details: Optional[dict] = None
    executed_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "check_name": self.check_name,
            "status": self.status.value,
            "message": self.message,
            "actions_attempted": self.actions_attempted,
            "actions_succeeded": self.actions_succeeded,
            "actions_failed": self.actions_failed,
            "details": self.details,
            "executed_at": self.executed_at.isoformat(),
        }


@dataclass
class RemediationReport:
    """Complete remediation report."""

    started_at: datetime
    completed_at: Optional[datetime] = None
    results: list[RemediationResult] = field(default_factory=list)
    dry_run: bool = False

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "dry_run": self.dry_run,
            "results": [r.to_dict() for r in self.results],
            "summary": {
                "total": len(self.results),
                "success": sum(1 for r in self.results if r.status == RemediationStatus.SUCCESS),
                "partial": sum(1 for r in self.results if r.status == RemediationStatus.PARTIAL),
                "failed": sum(1 for r in self.results if r.status == RemediationStatus.FAILED),
                "skipped": sum(1 for r in self.results if r.status == RemediationStatus.SKIPPED),
            },
        }


class AutoRemediator:
    """Automated remediation for common codebase issues."""

    def __init__(self, root: Optional[str] = None):
        self.root = Path(root) if root else Path(__file__).parent.parent
        self._fix_log: Dict[str, dict] = {}

    def get_fixable_issues(self, path: Optional[str] = None) -> List[dict]:
        """Scan path for fixable issues."""
        scan_path = Path(path) if path else self.root
        issues: List[dict] = []
        if not scan_path.exists():
            return issues
        py_files = list(scan_path.rglob("*.py")) if scan_path.is_dir() else [scan_path]
        for py_file in py_files:
            try:
                content = py_file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if "from __future__ import annotations" not in content and content.strip():
                issues.append(
                    {
                        "file": str(py_file),
                        "issue_type": "missing_future_annotations",
                        "description": f"Missing future annotations in {py_file.name}",
                        "fixable": True,
                    }
                )
            if re.search(r":\s*\w+\s*\|\s*None", content):
                issues.append(
                    {
                        "file": str(py_file),
                        "issue_type": "union_type_syntax",
                        "description": f"Python 3.10+ union syntax in {py_file.name}",
                        "fixable": True,
                    }
                )
        if scan_path.is_dir():
            for dirpath in scan_path.rglob("*"):
                if dirpath.is_dir() and any(dirpath.glob("*.py")):
                    init_file = dirpath / "__init__.py"
                    if not init_file.exists():
                        issues.append(
                            {
                                "file": str(init_file),
                                "issue_type": "missing_init",
                                "description": f"Missing __init__.py in {dirpath.name}/",
                                "fixable": True,
                            }
                        )
        return issues

    def apply_fixes(self, issues: List[dict], dry_run: bool = True) -> dict:
        """Apply fixes. Dry run by default."""
        fix_id = str(uuid.uuid4())[:8]
        results: dict = {
            "fix_id": fix_id,
            "dry_run": dry_run,
            "applied": 0,
            "skipped": 0,
            "errors": 0,
            "details": [],
        }
        backups: Dict[str, str] = {}
        for issue in issues:
            itype = issue.get("issue_type", "")
            fpath = issue.get("file", "")
            try:
                if itype == "missing_future_annotations" and not dry_run:
                    p = Path(fpath)
                    content = p.read_text(encoding="utf-8")
                    backups[fpath] = content
                    p.write_text(
                        "from __future__ import annotations\n\n" + content, encoding="utf-8"
                    )
                if itype == "missing_init" and not dry_run:
                    Path(fpath).write_text("", encoding="utf-8")
                if itype in ("missing_future_annotations", "missing_init", "union_type_syntax"):
                    results["applied"] += 1
                    results["details"].append({"file": fpath, "fix": itype})
                else:
                    results["skipped"] += 1
            except Exception as exc:
                results["errors"] += 1
                results["details"].append({"file": fpath, "error": str(exc)})
        if not dry_run:
            self._fix_log[fix_id] = {"backups": backups, "applied_at": datetime.now().isoformat()}
        return results

    def rollback_fixes(self, fix_id: str) -> bool:
        """Roll back applied fixes."""
        entry = self._fix_log.get(fix_id)
        if not entry:
            return False
        for fpath, content in entry.get("backups", {}).items():
            try:
                Path(fpath).write_text(content, encoding="utf-8")
            except OSError:
                return False
        del self._fix_log[fix_id]
        return True
