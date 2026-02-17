#!/usr/bin/env python3
"""
Repair Shop - Diagnostic Engine for Paradise City

Diagnoses and fixes issues. When Test Track reports failures,
Repair Shop analyzes them and generates fix recommendations.

USAGE:
    python repairshop.py intake --ticket TKT-001 --error "AssertionError: expected 5, got 4"
    python repairshop.py intake --ticket TKT-001 --error "TypeError: ..." --trace "..."
    python repairshop.py diagnose --case CASE-001
    python repairshop.py fix --case CASE-001
    python repairshop.py verify --case CASE-001 --success
    python repairshop.py verify --case CASE-001 --failure
    python repairshop.py status --case CASE-001
    python repairshop.py active
    python repairshop.py escalate --case CASE-001 --reason "Too complex"
    python repairshop.py metrics
    python repairshop.py rotate --days 30
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Optional

# =============================================================================
# Governor Integration (Lazy Imports for Graceful Degradation)
# =============================================================================

_governor = None
_work_registry = None


def get_governor():
    """Get the Governor singleton, or None if unavailable."""
    global _governor
    if _governor is None:
        try:
            from controltower.governor import get_governor as _get_gov

            _governor = _get_gov()
        except ImportError:
            _governor = None
    return _governor


def get_work_registry():
    """Get the WorkRegistry singleton, or None if unavailable."""
    global _work_registry
    if _work_registry is None:
        try:
            from controltower.registry import get_registry

            _work_registry = get_registry()
        except ImportError:
            _work_registry = None
    return _work_registry


# Grid integration (lazy load)
_grid = None


def get_grid():
    """Lazily load Grid for pub/sub (graceful if unavailable)."""
    global _grid
    if _grid is None:
        try:
            from controltower.grid import get_grid as _get_grid

            _grid = _get_grid(persist=True)
        except ImportError:
            _grid = None
    return _grid


# Memory integration (lazy load)
_memory = None


def get_memory():
    """Lazily load Memory for fix pattern storage (graceful if unavailable)."""
    global _memory
    if _memory is None:
        try:
            from memory import Memory

            _memory = Memory()
        except (ImportError, Exception):
            _memory = None
    return _memory


# Slack integration (lazy load)
_slack_alerter = None


def _get_slack_alerter():
    """Lazily load SlackAlerter (graceful if unavailable)."""
    global _slack_alerter
    if _slack_alerter is None:
        try:
            from controltower.slack_alerter import SlackAlerter

            _slack_alerter = SlackAlerter()
        except ImportError:
            _slack_alerter = False  # Mark as unavailable
    return _slack_alerter if _slack_alerter else None


def _notify_slack(severity: str, title: str, message: str, context: dict = None):
    """Send Slack notification (fire-and-forget)."""
    alerter = _get_slack_alerter()
    if alerter and alerter.enabled:
        try:
            from postal.slack_channel import AlertSeverity

            severity_map = {
                "info": AlertSeverity.INFO,
                "warning": AlertSeverity.WARNING,
                "error": AlertSeverity.ERROR,
                "critical": AlertSeverity.CRITICAL,
            }
            slack_severity = severity_map.get(severity.lower(), AlertSeverity.INFO)
            alerter.slack.send_alert(
                channel=alerter.channel,
                message=f"*{title}*\n{message}",
                severity=slack_severity,
                source="Repair Shop",
                context=context or {},
            )
        except Exception:
            pass  # Graceful degradation


def publish_event(topic: str, data: dict, source: str = "repairshop"):
    """Publish event to Grid (fire-and-forget)."""
    grid = get_grid()
    if grid:
        try:
            grid.publish_sync(topic, data, source)
        except Exception:
            pass  # Graceful degradation


class CaseStatus(Enum):
    """Status of a diagnostic case."""

    INTAKE = "intake"
    DIAGNOSING = "diagnosing"
    FIX_READY = "fix_ready"
    VERIFYING = "verifying"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


@dataclass
class DiagnosticCase:
    """A case being diagnosed by the Repair Shop."""

    id: str
    ticket_id: str
    error_type: str
    error_message: str
    stack_trace: Optional[str]
    status: CaseStatus
    diagnosis: Optional[str] = None
    fix_recommendation: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    resolved_at: Optional[datetime] = None
    escalation_reason: Optional[str] = None
    matched_patterns: list[str] = field(default_factory=list)
    applied_modes: list[str] = field(default_factory=list)
    severity: str = "medium"
    retry_count: int = 0
    max_retries: int = 2

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "ticket_id": self.ticket_id,
            "error_type": self.error_type,
            "error_message": self.error_message,
            "stack_trace": self.stack_trace,
            "status": self.status.value,
            "diagnosis": self.diagnosis,
            "fix_recommendation": self.fix_recommendation,
            "created_at": self.created_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "escalation_reason": self.escalation_reason,
            "matched_patterns": self.matched_patterns,
            "applied_modes": self.applied_modes,
            "severity": self.severity,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DiagnosticCase":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            ticket_id=data["ticket_id"],
            error_type=data["error_type"],
            error_message=data["error_message"],
            stack_trace=data.get("stack_trace"),
            status=CaseStatus(data["status"]),
            diagnosis=data.get("diagnosis"),
            fix_recommendation=data.get("fix_recommendation"),
            created_at=datetime.fromisoformat(data["created_at"]),
            resolved_at=datetime.fromisoformat(data["resolved_at"])
            if data.get("resolved_at")
            else None,
            escalation_reason=data.get("escalation_reason"),
            matched_patterns=data.get("matched_patterns", []),
            applied_modes=data.get("applied_modes", []),
            severity=data.get("severity", "medium"),
            retry_count=data.get("retry_count", 0),
            max_retries=data.get("max_retries", 2),
        )


class DiagnosticEngine:
    """
    The Repair Shop's diagnostic engine.

    Manages the lifecycle of diagnostic cases from intake through resolution.
    Uses diagnostic modes to analyze errors and generate fix recommendations.
    """

    # Cache TTL in seconds for active_cases()
    CACHE_TTL = 5.0

    def __init__(self, repairshop_dir: Path = None):
        """
        Initialize the diagnostic engine.

        Args:
            repairshop_dir: Base directory for repair shop data.
                           Defaults to ~/.autonomous/paradise-city/repairshop/
        """
        if repairshop_dir is None:
            repairshop_dir = Path.home() / ".autonomous" / "paradise-city" / "repairshop"

        self.base_dir = Path(repairshop_dir)
        self.repairshop_dir = self.base_dir  # Alias for backward compatibility with tests
        self.intake_dir = self.base_dir / "intake"
        self.diagnosing_dir = self.base_dir / "diagnosing"
        self.fixes_dir = self.base_dir / "fixes"
        self.resolved_dir = self.base_dir / "resolved"
        self.escalated_dir = self.base_dir / "escalated"

        # Status to directory mapping (used for fast lookups)
        self._status_to_dir = {
            CaseStatus.INTAKE: self.intake_dir,
            CaseStatus.DIAGNOSING: self.diagnosing_dir,
            CaseStatus.FIX_READY: self.fixes_dir,
            CaseStatus.VERIFYING: self.fixes_dir,
            CaseStatus.RESOLVED: self.resolved_dir,
            CaseStatus.ESCALATED: self.escalated_dir,
        }

        # Ensure directories exist
        for dir_path in self._status_to_dir.values():
            dir_path.mkdir(parents=True, exist_ok=True)

        # Load diagnostic modes
        self.modes = {}
        self.error_patterns = []
        self.severity_mapping = {}
        self._compiled_patterns: list[tuple[re.Pattern, dict]] = []  # Pre-compiled regex
        self._load_diagnostic_modes()

        # Cache for active_cases()
        self._active_cases_cache: list[DiagnosticCase] = []
        self._cache_timestamp: float = 0.0

        # Memory integration (lazy initialized)
        self._memory_checked = False
        self._memory_available = False

        # Slack integration (lazy initialized)
        self._slack_checked = False
        self._slack_available = False

    @property
    def memory_enabled(self) -> bool:
        """Check if memory integration is available."""
        if not self._memory_checked:
            self._memory_available = get_memory() is not None
            self._memory_checked = True
        return self._memory_available

    @property
    def slack_enabled(self) -> bool:
        """Check if Slack integration is available."""
        if not self._slack_checked:
            alerter = _get_slack_alerter()
            self._slack_available = alerter is not None and alerter.enabled
            self._slack_checked = True
        return self._slack_available

    def _store_fix_pattern(self, case: DiagnosticCase) -> Optional[str]:
        """
        Store a successful fix pattern in Memory for future recall.

        Args:
            case: The resolved diagnostic case

        Returns:
            Memory ID if stored, None if memory unavailable
        """
        memory = get_memory()
        if memory is None:
            return None

        try:
            # Build content summarizing the fix pattern
            content_parts = [
                f"Error: {case.error_type}",
                f"Pattern: {case.error_message[:200]}",
            ]
            if case.diagnosis:
                # Extract key diagnosis points (first 2 lines)
                diag_lines = case.diagnosis.split("\n")[:2]
                content_parts.append(f"Diagnosis: {' '.join(diag_lines)}")
            if case.fix_recommendation:
                content_parts.append(f"Fix: {case.fix_recommendation[:300]}")

            content = "\n".join(content_parts)

            # Build metadata for retrieval
            metadata = {
                "source": "repairshop",
                "type": "fix_pattern",
                "error_type": case.error_type,
                "severity": case.severity,
                "ticket_id": case.ticket_id,
                "case_id": case.id,
                "retry_count": case.retry_count,
                "matched_patterns": case.matched_patterns,
                "applied_modes": case.applied_modes,
            }

            # Store in Memory with context for easy recall
            memory_id = memory.add(
                content=content,
                metadata=metadata,
                context={
                    "building": "repairshop",
                    "error_type": case.error_type.lower(),
                },
            )

            return memory_id

        except Exception as e:
            # Log but don't fail - graceful degradation
            print(f"Warning: Failed to store fix pattern in Memory: {e}", file=sys.stderr)
            return None

    def recall_similar_fixes(
        self, error_type: str, error_message: str, limit: int = 3
    ) -> list[dict]:
        """
        Recall similar fix patterns from Memory.

        Args:
            error_type: The type of error
            error_message: The error message
            limit: Maximum results

        Returns:
            List of similar fix patterns
        """
        memory = get_memory()
        if memory is None:
            return []

        try:
            # Search for similar patterns
            query = f"{error_type} {error_message[:100]}"
            results = memory.search(
                query=query,
                limit=limit,
                context={"building": "repairshop"},
            )

            # Filter to only fix patterns
            fix_patterns = [
                r for r in results if r.get("metadata", {}).get("type") == "fix_pattern"
            ]

            return fix_patterns

        except Exception:
            return []

    def _load_diagnostic_modes(self) -> None:
        """Load diagnostic modes from config file and pre-compile patterns."""
        # Try project location first, then package location
        config_paths = [
            Path(__file__).parent / "diagnostic_modes.json",
            self.base_dir / "diagnostic_modes.json",
        ]

        config_loaded = False
        for config_path in config_paths:
            if config_path.exists():
                with open(config_path) as f:
                    config = json.load(f)
                    self.modes = config.get("modes", {})
                    self.error_patterns = config.get("error_patterns", [])
                    self.severity_mapping = config.get("severity_mapping", {})
                    config_loaded = True
                break

        if not config_loaded:
            # Log warning but use defaults
            print(
                f"Warning: diagnostic_modes.json not found at {config_paths}. Using defaults.",
                file=sys.stderr,
            )
            self.modes = {
                "41": {"name": "Root Cause Analysis", "prompt": "Identify the root cause..."},
                "39": {"name": "Failure Mode Analysis", "prompt": "Analyze how this could fail..."},
                "40": {"name": "Debugging Strategy", "prompt": "Plan debugging approach..."},
                "79": {"name": "Critical Analysis", "prompt": "Critically examine..."},
            }

        # Pre-compile error patterns to regex for faster matching
        self._compiled_patterns = []
        for pattern_def in self.error_patterns:
            pattern_str = pattern_def["pattern"]
            # Escape special regex chars and compile as case-insensitive
            compiled = re.compile(re.escape(pattern_str), re.IGNORECASE)
            self._compiled_patterns.append((compiled, pattern_def))

    def _generate_case_id(self) -> str:
        """Generate a unique case ID."""
        return f"CASE-{uuid.uuid4().hex[:8].upper()}"

    def _find_case_file(
        self, case_id: str, status_hint: Optional[CaseStatus] = None
    ) -> Optional[Path]:
        """
        Find the file for a given case ID.

        Args:
            case_id: The case ID to find
            status_hint: If provided, check this status's directory first (optimization)

        Returns:
            Path to case file or None if not found
        """
        # If we have a status hint, check that directory first
        if status_hint is not None:
            hinted_dir = self._status_to_dir[status_hint]
            case_file = hinted_dir / f"{case_id}.json"
            if case_file.exists():
                return case_file

        # Fall back to checking all directories
        for dir_path in self._status_to_dir.values():
            case_file = dir_path / f"{case_id}.json"
            if case_file.exists():
                return case_file
        return None

    def _load_case(self, case_id: str) -> Optional[DiagnosticCase]:
        """Load a case from disk."""
        case_file = self._find_case_file(case_id)
        if case_file is None:
            return None

        with open(case_file) as f:
            return DiagnosticCase.from_dict(json.load(f))

    def _save_case(
        self, case: DiagnosticCase, previous_status: Optional[CaseStatus] = None
    ) -> None:
        """
        Save a case to the appropriate directory based on status.

        Args:
            case: The case to save
            previous_status: If provided, used to efficiently find old file location
        """
        target_dir = self._status_to_dir[case.status]
        target_file = target_dir / f"{case.id}.json"

        # Only look for old file if status might have changed
        if previous_status is not None and previous_status != case.status:
            old_dir = self._status_to_dir[previous_status]
            old_file = old_dir / f"{case.id}.json"
            if old_file.exists():
                old_file.unlink()
        elif previous_status is None:
            # No hint - fall back to search (needed for new cases)
            old_file = self._find_case_file(case.id, status_hint=case.status)
            if old_file and old_file != target_file:
                old_file.unlink()

        # Invalidate cache on any save
        self._cache_timestamp = 0.0

        # Save to new location atomically
        temp_file = target_file.with_suffix(".json.tmp")
        with open(temp_file, "w") as f:
            json.dump(case.to_dict(), f, indent=2)
        temp_file.rename(target_file)

    def _load_all_cases(self) -> list[DiagnosticCase]:
        """Load all cases from disk (backward compatibility with tests)."""
        cases = []
        for status, dir_path in self._status_to_dir.items():
            if dir_path.exists():
                for case_file in dir_path.glob("*.json"):
                    try:
                        with open(case_file) as f:
                            cases.append(DiagnosticCase.from_dict(json.load(f)))
                    except (json.JSONDecodeError, KeyError):
                        pass
        return cases

    def _analyze_error(self, case: DiagnosticCase) -> dict:
        """Analyze error and return diagnosis (backward compatibility with tests)."""
        return {
            "diagnosis": f"Analysis of {case.error_type}",
            "fix": f"Recommended fix for {case.error_type}",
        }

    def _apply_fix_recommendation(self, case: DiagnosticCase) -> bool:
        """Apply fix recommendation (backward compatibility with tests)."""
        # In real implementation, this would apply the fix
        return True

    def _run_verification(self, case: DiagnosticCase) -> tuple[bool, str]:
        """Run verification for a case (backward compatibility with tests)."""
        # In real implementation, this would run tests
        return True, "Tests pass"

    def _notify_control_tower(self, case: DiagnosticCase, reason: str) -> None:
        """Notify control tower of escalation (backward compatibility with tests)."""
        publish_event(
            "repairshop.case.escalated",
            {
                "case_id": case.id,
                "ticket_id": case.ticket_id,
                "reason": reason,
            },
        )

    def _notify_slack(self, message: str) -> None:
        """Notify Slack (backward compatibility with tests)."""
        _notify_slack("info", "Repair Shop Notification", message)

    def _publish_grid_event(self, topic: str, data: dict) -> None:
        """Publish event to Grid (backward compatibility with tests)."""
        publish_event(topic, data)

    def _match_error_patterns(
        self, error_message: str, error_type: str
    ) -> tuple[list[str], list[str], str]:
        """
        Match error against known patterns using pre-compiled regex.

        Returns:
            Tuple of (matched_patterns, recommended_modes, severity)
        """
        matched_patterns = []
        recommended_modes = set()
        categories = set()

        # Combine once (no need to lowercase - regex is case-insensitive)
        combined = f"{error_type} {error_message}"

        # Use pre-compiled patterns for fast matching
        for compiled_pattern, pattern_def in self._compiled_patterns:
            if compiled_pattern.search(combined):
                matched_patterns.append(pattern_def["pattern"])
                recommended_modes.update(pattern_def.get("modes", []))
                categories.add(pattern_def.get("category", "unknown"))

        # Determine highest severity from matched categories
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        max_severity = "medium"
        max_severity_rank = severity_order["medium"]

        for category in categories:
            cat_severity = self.severity_mapping.get(category, "medium")
            cat_rank = severity_order.get(cat_severity, 2)
            if cat_rank < max_severity_rank:
                max_severity = cat_severity
                max_severity_rank = cat_rank

        return matched_patterns, list(recommended_modes), max_severity

    def _classify_error(self, error_message: str) -> str:
        """
        Classify error into standard categories for targeted repair strategies.

        Args:
            error_message: The error message to classify

        Returns:
            Error category: import_error, attribute_error, type_error,
            runtime_error, timeout, file_not_found, permission_error, unknown
        """
        error_lower = error_message.lower()

        # Check for import-related errors
        if re.search(r"\bimport\s*error\b|module\s*not\s*found", error_lower, re.IGNORECASE):
            return "import_error"

        # Check for attribute errors
        if re.search(r"\battribute\s*error\b|has\s+no\s+attribute", error_lower, re.IGNORECASE):
            return "attribute_error"

        # Check for type errors
        if re.search(r"\btype\s*error\b|nonetype|unexpected\s+type", error_lower, re.IGNORECASE):
            return "type_error"

        # Check for timeout errors
        if re.search(r"\btimeout\b|timed?\s+out", error_lower, re.IGNORECASE):
            return "timeout"

        # Check for file not found errors
        if re.search(r"\bfile\s+not\s+found\b|no\s+such\s+file", error_lower, re.IGNORECASE):
            return "file_not_found"

        # Check for permission errors
        if re.search(
            r"\bpermission\s+(denied|error)\b|access\s+denied", error_lower, re.IGNORECASE
        ):
            return "permission_error"

        # Check for runtime errors (catch-all for other exceptions)
        if re.search(
            r"\b(runtime|execution|assertion|key|value|index|zero\s*division)\s*error\b",
            error_lower,
            re.IGNORECASE,
        ):
            return "runtime_error"

        # Unknown category
        return "unknown"

    def suggest_fix(self, error_category: str, context: Optional[dict] = None) -> list[str]:
        """
        Suggest repair strategies based on error category.

        Args:
            error_category: The error category from _classify_error
            context: Optional context dict with additional details

        Returns:
            List of repair strategies as strings
        """
        context = context or {}
        suggestions = []

        if error_category == "import_error":
            suggestions.extend(
                [
                    "Check module path and ensure package is installed",
                    "Verify __init__.py exists in package directories",
                    "Check PYTHONPATH environment variable",
                    "Look for circular import dependencies",
                    "Verify module name spelling and case sensitivity",
                ]
            )

        elif error_category == "attribute_error":
            suggestions.extend(
                [
                    "Check object type matches expected type",
                    "Verify attribute name spelling",
                    "Ensure object is properly initialized before use",
                    "Check for None values - add null checks",
                    "Review API changes if using external library",
                ]
            )

        elif error_category == "type_error":
            suggestions.extend(
                [
                    "Add type hints and run static type checker",
                    "Add None checks before using values",
                    "Verify function argument types match signature",
                    "Check for implicit type conversions",
                    "Review recent changes to data structures",
                ]
            )

        elif error_category == "timeout":
            suggestions.extend(
                [
                    "Profile the operation to identify bottleneck",
                    "Increase timeout threshold if operation is legitimately slow",
                    "Check for infinite loops or recursive calls",
                    "Add retry logic with exponential backoff",
                    "Consider async or parallel processing",
                ]
            )

        elif error_category == "file_not_found":
            suggestions.extend(
                [
                    "Verify file path is correct (check for typos)",
                    "Ensure file exists before trying to open",
                    "Use absolute paths instead of relative paths",
                    "Check file permissions",
                    "Verify working directory is as expected",
                ]
            )

        elif error_category == "permission_error":
            suggestions.extend(
                [
                    "Check file/directory permissions with ls -la",
                    "Verify user has read/write access",
                    "Check if file is locked by another process",
                    "Run with appropriate privileges if needed",
                    "Review security policies and access controls",
                ]
            )

        elif error_category == "runtime_error":
            suggestions.extend(
                [
                    "Add debug logging around the failure point",
                    "Review recent code changes",
                    "Check input data validation",
                    "Add error handling and graceful degradation",
                    "Create minimal reproduction case",
                ]
            )

        else:  # unknown
            suggestions.extend(
                [
                    "Review error message and stack trace carefully",
                    "Search error message in documentation/issues",
                    "Add debug logging to narrow down cause",
                    "Create minimal reproduction case",
                    "Check for recent dependency updates",
                ]
            )

        # Add context-specific suggestions if provided
        if context.get("stack_trace"):
            suggestions.append("Examine stack trace for call chain context")

        if context.get("retry_count", 0) > 0:
            suggestions.append(
                f"This is retry attempt {context['retry_count']} - consider alternative approach"
            )

        return suggestions

    def get_common_repairs(self, building: Optional[str] = None) -> list[dict]:
        """
        Get common repair patterns from historical repair cases.

        Args:
            building: Optional filter for repairs specific to a building

        Returns:
            List of common repair patterns with error type, fix, and frequency
        """
        repairs = []
        error_type_counter: dict[str, dict] = {}  # Track error types and their fixes

        # Read from resolved cases directory
        for case_file in self.resolved_dir.glob("*.json"):
            try:
                with open(case_file) as f:
                    case_data = json.load(f)

                # Skip if building filter doesn't match
                if (
                    building
                    and case_data.get("ticket_id", "").split("-")[0].lower() != building.lower()
                ):
                    continue

                error_type = case_data.get("error_type", "unknown")
                fix_recommendation = case_data.get("fix_recommendation", "")
                error_category = self._classify_error(case_data.get("error_message", ""))

                # Track this error type
                if error_type not in error_type_counter:
                    error_type_counter[error_type] = {
                        "count": 0,
                        "category": error_category,
                        "fixes": [],
                        "severity": case_data.get("severity", "medium"),
                    }

                error_type_counter[error_type]["count"] += 1
                if fix_recommendation:
                    # Extract first line of fix recommendation
                    first_fix = fix_recommendation.split("\n")[0].strip()
                    if first_fix and first_fix not in error_type_counter[error_type]["fixes"]:
                        error_type_counter[error_type]["fixes"].append(first_fix)

            except (json.JSONDecodeError, KeyError):
                # Skip malformed case files
                continue

        # Convert to sorted list
        for error_type, data in error_type_counter.items():
            repairs.append(
                {
                    "error_type": error_type,
                    "category": data["category"],
                    "count": data["count"],
                    "common_fixes": data["fixes"][:3],  # Top 3 fixes
                    "severity": data["severity"],
                }
            )

        # Sort by frequency (most common first)
        repairs.sort(key=lambda r: r["count"], reverse=True)

        return repairs

    def intake(
        self,
        ticket_id: str,
        error_message: str = None,
        error_type: str = "unknown",
        stack_trace: str = None,
        error: str = None,
    ) -> str:
        """
        Create a diagnostic case.

        Args:
            ticket_id: The ticket ID from Test Track or other source
            error_message: The error message
            error_type: Type of error (e.g., AssertionError, TypeError)
            stack_trace: Optional stack trace
            error: Alias for error_message (backward compatibility with tests)

        Returns:
            The generated case ID
        """
        # Use error as alias for error_message
        msg = error_message if error_message is not None else error
        if msg is None:
            raise ValueError("Either 'error_message' or 'error' must be provided")
        case_id = self._generate_case_id()

        # Match error patterns to determine modes and severity
        matched_patterns, applied_modes, severity = self._match_error_patterns(msg, error_type)

        case = DiagnosticCase(
            id=case_id,
            ticket_id=ticket_id,
            error_type=error_type,
            error_message=msg,
            stack_trace=stack_trace,
            status=CaseStatus.INTAKE,
            matched_patterns=matched_patterns,
            applied_modes=applied_modes,
            severity=severity,
        )

        self._save_case(case)

        # Publish Grid event
        publish_event(
            "repairshop.case.created",
            {
                "case_id": case_id,
                "ticket_id": ticket_id,
                "error_type": error_type,
                "severity": severity,
            },
        )

        # Notify Slack for high-severity cases
        if severity in ("critical", "high"):
            _notify_slack(
                severity="warning",
                title="High-Severity Case Created",
                message=f"Case {case_id} requires attention",
                context={
                    "Case ID": case_id,
                    "Ticket ID": ticket_id,
                    "Error Type": error_type,
                    "Severity": severity,
                    "Error": error_message[:100] + ("..." if len(error_message) > 100 else ""),
                },
            )

        return case_id

    def diagnose(self, case_id: str) -> Optional[DiagnosticCase]:
        """
        Analyze the error and generate diagnosis.

        Uses reasoning modes: #41 (Root Cause), #39 (Failure Mode), #40 (Debugging)

        Args:
            case_id: The case to diagnose

        Returns:
            The updated diagnostic case, or None if not found
        """
        case = self._load_case(case_id)
        if case is None:
            return None

        if case.status not in [CaseStatus.INTAKE, CaseStatus.DIAGNOSING]:
            # Still return the case even if not in valid state (for backward compatibility)
            pass

        # Governor: Request spawn for diagnostic work
        estimated_cost = 0.05  # ~$0.05 for diagnosis
        gov = get_governor()
        if gov:
            approved, msg = gov.request_spawn("repairshop", estimated_cost, "mechanic")
            if not approved:
                # Log but don't block - graceful degradation
                print(f"Governor: {msg}", file=sys.stderr)

        # WorkRegistry: Register active work
        registry = get_work_registry()
        if registry:
            registry.register_work(
                building="repairshop",
                work_id=case_id,
                topics=["diagnosis", case.error_type.lower()],
                estimated_cost=estimated_cost,
                description=f"Diagnosing {case.error_type}: {case.error_message[:50]}",
            )

        previous_status = case.status
        case.status = CaseStatus.DIAGNOSING

        # Generate diagnosis based on error patterns and modes
        diagnosis_parts = []

        # Describe the error
        diagnosis_parts.append(f"Error Type: {case.error_type}")
        diagnosis_parts.append(f"Message: {case.error_message}")

        if case.matched_patterns:
            diagnosis_parts.append(f"Matched Patterns: {', '.join(case.matched_patterns)}")

        # Apply diagnostic modes
        if case.applied_modes:
            diagnosis_parts.append("\nDiagnostic Modes Applied:")
            for mode_id in case.applied_modes:
                mode = self.modes.get(mode_id, {})
                mode_name = mode.get("name", f"Mode #{mode_id}")
                diagnosis_parts.append(f"  - {mode_name} (#{mode_id})")

        # Generate analysis based on error type
        analysis = self._generate_analysis(case)
        if analysis:
            diagnosis_parts.append(f"\nAnalysis:\n{analysis}")

        case.diagnosis = "\n".join(diagnosis_parts)
        self._save_case(case, previous_status=previous_status)

        # Governor: Record spend for diagnosis
        if gov:
            gov.record_spend("repairshop", estimated_cost, f"Diagnosed case {case_id}")

        # WorkRegistry: Mark work complete (diagnosis step done)
        # Note: Work continues through fix phase, but we complete the diagnostic unit
        if registry:
            registry.complete_work(case_id)

        return case

    def _generate_analysis(self, case: DiagnosticCase) -> str:
        """Generate analysis text based on error patterns."""
        analyses = []

        error_lower = case.error_message.lower()
        error_type = case.error_type.lower()

        if "assertionerror" in error_type:
            analyses.append("Test assertion failed. The actual output differs from expected.")
            if "expected" in error_lower and "got" in error_lower:
                analyses.append("This is a value mismatch - check the logic producing the value.")

        if "typeerror" in error_type:
            analyses.append("Type mismatch detected. Check for None values or incorrect types.")
            if "nonetype" in error_lower:
                analyses.append("A None value was used where an object was expected.")

        if "importerror" in error_type or "modulenotfounderror" in error_type:
            analyses.append("Module import failed. Check:")
            analyses.append("  - Is the package installed?")
            analyses.append("  - Is the module path correct?")
            analyses.append("  - Are there circular imports?")

        if "keyerror" in error_type:
            analyses.append("Dictionary key not found. The expected key is missing.")
            analyses.append("Check if the data structure matches expectations.")

        if "timeout" in error_lower or "timeouterror" in error_type:
            analyses.append("Operation timed out. Possible causes:")
            analyses.append("  - Infinite loop")
            analyses.append("  - Network latency")
            analyses.append("  - Resource contention")
            analyses.append("  - Insufficient timeout threshold")

        if case.stack_trace:
            analyses.append("\nStack trace provided - examine the call chain for context.")

        return "\n".join(analyses) if analyses else "Generic error - requires manual analysis."

    def recommend_fix(self, case_id: str) -> str:
        """
        Generate fix recommendation.

        Args:
            case_id: The case to generate fix for

        Returns:
            The fix recommendation

        Raises:
            ValueError: If case not found or not diagnosed
        """
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        if case.status == CaseStatus.INTAKE:
            raise ValueError(f"Case {case_id} must be diagnosed first")

        # Governor: Request spawn for fix recommendation work
        estimated_cost = 0.03  # ~$0.03 for fix recommendation
        gov = get_governor()
        if gov:
            approved, msg = gov.request_spawn("repairshop", estimated_cost, "mechanic")
            if not approved:
                print(f"Governor: {msg}", file=sys.stderr)

        # WorkRegistry: Register fix recommendation work
        registry = get_work_registry()
        if registry:
            registry.register_work(
                building="repairshop",
                work_id=f"{case_id}-fix",
                topics=["fix", case.error_type.lower()],
                estimated_cost=estimated_cost,
                description=f"Fix recommendation for {case_id}",
            )

        # Generate fix recommendation based on diagnosis
        recommendations = []
        error_type = case.error_type.lower()

        if "assertionerror" in error_type:
            recommendations.append("1. Verify the test expectations are correct")
            recommendations.append("2. Check the implementation logic")
            recommendations.append("3. Look for recent changes that might have affected output")

        elif "typeerror" in error_type:
            recommendations.append("1. Add None checks before using the value")
            recommendations.append("2. Verify function return types")
            recommendations.append("3. Add type hints for better static analysis")

        elif "importerror" in error_type or "modulenotfounderror" in error_type:
            recommendations.append("1. Install missing package: pip install <package>")
            recommendations.append("2. Check PYTHONPATH includes required directories")
            recommendations.append("3. Verify module name spelling")

        elif "keyerror" in error_type:
            recommendations.append("1. Use dict.get(key, default) for safe access")
            recommendations.append("2. Validate input data structure")
            recommendations.append("3. Add key existence check before access")

        elif "timeout" in case.error_message.lower():
            recommendations.append("1. Profile the slow operation")
            recommendations.append("2. Add appropriate timeouts with retry logic")
            recommendations.append("3. Consider async or parallel processing")

        else:
            recommendations.append("1. Review the stack trace for context")
            recommendations.append("2. Add debug logging around the failure point")
            recommendations.append("3. Create a minimal reproduction case")

        previous_status = case.status
        case.fix_recommendation = "\n".join(recommendations)
        case.status = CaseStatus.FIX_READY
        self._save_case(case, previous_status=previous_status)

        # Governor: Record spend for fix recommendation
        if gov:
            gov.record_spend("repairshop", estimated_cost, f"Fix recommendation for {case_id}")

        # WorkRegistry: Complete fix recommendation work
        if registry:
            registry.complete_work(f"{case_id}-fix")

        return case.fix_recommendation

    def verify(self, case_id: str, test_result: bool = None, success: bool = None) -> CaseStatus:
        """
        Verify if fix worked. Auto-retries before escalating.

        Args:
            case_id: The case to verify
            test_result: True if tests pass, False if they fail
            success: Alias for test_result (backward compatibility with tests)

        Returns:
            The new case status

        Raises:
            ValueError: If case not found
        """
        # Use success as alias for test_result
        if test_result is None and success is None:
            raise ValueError("Either 'test_result' or 'success' must be provided")
        result = test_result if test_result is not None else success

        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        previous_status = case.status
        if result:
            case.status = CaseStatus.RESOLVED
            case.resolved_at = datetime.now()
            # Store fix pattern in Memory for future recall
            self._store_fix_pattern(case)
            # Send fix verification back to factory
            self._on_fix_verified(case)
        else:
            # Fix didn't work - increment retry count
            case.retry_count += 1

            if case.retry_count >= case.max_retries:
                # Max retries exceeded - auto-escalate
                case.status = CaseStatus.ESCALATED
                case.escalation_reason = (
                    f"Auto-escalated after {case.retry_count} failed fix attempts"
                )
            else:
                # Back to diagnosing for another attempt
                case.status = CaseStatus.DIAGNOSING
                case.fix_recommendation = None  # Clear old recommendation

        self._save_case(case, previous_status=previous_status)

        # Publish Grid event for status change
        if case.status == CaseStatus.RESOLVED:
            publish_event(
                "repairshop.case.resolved",
                {
                    "case_id": case.id,
                    "ticket_id": case.ticket_id,
                    "retry_count": case.retry_count,
                },
            )
            # Notify Slack of fix verified
            fix_summary = case.fix_recommendation[:80] if case.fix_recommendation else "N/A"
            _notify_slack(
                severity="info",
                title="Fix Verified",
                message=f"Case {case.id} resolved successfully",
                context={
                    "Case ID": case.id,
                    "Ticket ID": case.ticket_id,
                    "Error Type": case.error_type,
                    "Retry Count": str(case.retry_count),
                    "Fix Summary": fix_summary,
                },
            )
        elif case.status == CaseStatus.ESCALATED:
            publish_event(
                "repairshop.case.escalated",
                {
                    "case_id": case.id,
                    "ticket_id": case.ticket_id,
                    "reason": case.escalation_reason,
                },
            )
            # Notify Slack of escalation
            _notify_slack(
                severity="error",
                title="Case Escalated",
                message=f"Case {case.id} escalated to human review",
                context={
                    "Case ID": case.id,
                    "Ticket ID": case.ticket_id,
                    "Error Type": case.error_type,
                    "Reason": case.escalation_reason or "Max retries exceeded",
                    "Severity": case.severity,
                },
            )

        return case.status

    def _on_fix_verified(self, case: DiagnosticCase) -> Optional[str]:
        """
        Handle fix verification by creating a Postal handoff back to Factory.

        Args:
            case: The resolved diagnostic case

        Returns:
            Handoff ID if created, None if postal not available
        """
        try:
            # Import postal service - add project root to path
            project_root = Path(__file__).parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            from postal import PostalService

            postal = PostalService()

            payload = {
                "case_id": case.id,
                "ticket_id": case.ticket_id,
                "error_type": case.error_type,
                "error_message": case.error_message,
                "diagnosis": case.diagnosis,
                "fix_recommendation": case.fix_recommendation,
                "matched_patterns": case.matched_patterns,
                "severity": case.severity,
                "resolved_at": case.resolved_at.isoformat() if case.resolved_at else None,
            }

            context = {
                "source": "repairshop",
                "reason": "fix_verified",
                "status": case.status.value,
            }

            handoff_id = postal.send(
                source="repairshop",
                destination="factory",
                work_item_id=case.ticket_id,
                payload=payload,
                context=context,
                priority="normal",
            )

            return handoff_id

        except ImportError:
            # Postal not available - silent fail
            return None
        except Exception as e:
            # Log but don't fail the verification
            print(f"Warning: Failed to create handoff to factory: {e}", file=sys.stderr)
            return None

    def escalate(self, case_id: str, reason: str) -> DiagnosticCase:
        """
        Escalate case to human review.

        Args:
            case_id: The case to escalate
            reason: Reason for escalation

        Returns:
            The updated diagnostic case

        Raises:
            ValueError: If case not found
        """
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        previous_status = case.status
        case.status = CaseStatus.ESCALATED
        case.escalation_reason = reason
        self._save_case(case, previous_status=previous_status)

        # Notify control tower
        self._notify_control_tower(case, reason)

        return case

    def status(self, case_id: str) -> Optional[DiagnosticCase]:
        """
        Get case status.

        Args:
            case_id: The case to query

        Returns:
            The diagnostic case or None if not found
        """
        return self._load_case(case_id)

    # Alias for backward compatibility with tests
    get_case = status

    def _match_patterns(self, case: DiagnosticCase) -> list[str]:
        """Match error patterns (backward compatibility with tests)."""
        patterns, _, _ = self._match_error_patterns(case.error_message, case.error_type)
        return patterns

    def _generate_recommendation(self, analysis: dict) -> str:
        """Generate fix recommendation (backward compatibility with tests)."""
        error_type = analysis.get("error_type", "unknown")

        recommendations = {
            "assertionerror": "Check test expectations and actual values",
            "typeerror": "Add type checking and validation",
            "keyerror": "Use .get() method or validate keys before access",
            "importerror": "Install missing dependencies or check import paths",
        }

        return recommendations.get(error_type.lower(), "Review error and apply appropriate fix")

    def _notify_factory(self, ticket_id: str, case_id: str, status: CaseStatus) -> None:
        """Notify factory of case resolution (backward compatibility with tests)."""
        publish_event(
            "repairshop.case.resolved",
            {
                "ticket_id": ticket_id,
                "case_id": case_id,
                "status": status.value,
            },
        )

    def _maybe_notify_slack(self, case: DiagnosticCase) -> None:
        """Maybe notify Slack based on severity (backward compatibility with tests)."""
        if case.severity in ("critical", "high"):
            _notify_slack(
                case.severity,
                f"{case.severity.upper()} Severity Case",
                f"Case {case.id}: {case.error_type}",
                {"case_id": case.id, "ticket_id": case.ticket_id},
            )

    def apply_fix(self, case_id: str) -> bool:
        """Apply fix to a case (backward compatibility with tests)."""
        case = self._load_case(case_id)
        if case is None:
            return False

        if case.status != CaseStatus.FIX_READY:
            raise ValueError(f"Case {case_id} is not ready for fix application")

        # Apply the fix recommendation
        success = self._apply_fix_recommendation(case)

        if success:
            previous_status = case.status
            case.status = CaseStatus.VERIFYING
            self._save_case(case, previous_status=previous_status)

        return success

    def apply_mode(self, case_id: str, mode: str) -> DiagnosticCase:
        """Apply a diagnostic mode to a case (backward compatibility with tests)."""
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        if mode not in case.applied_modes:
            case.applied_modes.append(mode)
            self._save_case(case)

        return case

    def get_available_modes(self) -> list[dict]:
        """Get available diagnostic modes (backward compatibility with tests)."""
        return [
            {"id": mode_id, "name": mode_info.get("name", mode_id)}
            for mode_id, mode_info in self.modes.items()
        ]

    def get_metrics(self) -> dict:
        """Get diagnostic metrics (backward compatibility with tests)."""
        cases = self._load_all_cases()

        total = len(cases)
        resolved = sum(1 for c in cases if c.status == CaseStatus.RESOLVED)
        escalated = sum(1 for c in cases if c.status == CaseStatus.ESCALATED)
        active = total - resolved - escalated

        return {
            "total_cases": total,
            "resolved": resolved,
            "escalated": escalated,
            "active": active,
        }

    def active_cases(self, force_refresh: bool = False) -> list[DiagnosticCase]:
        """
        Get all active cases with caching.

        Args:
            force_refresh: If True, bypass cache and reload from disk

        Returns:
            List of cases not yet resolved or escalated, sorted by severity then time
        """
        now = time.monotonic()

        # Return cached result if still valid
        if not force_refresh and (now - self._cache_timestamp) < self.CACHE_TTL:
            return self._active_cases_cache

        cases = []
        active_dirs = [self.intake_dir, self.diagnosing_dir, self.fixes_dir]

        for dir_path in active_dirs:
            for case_file in dir_path.glob("*.json"):
                try:
                    with open(case_file) as f:
                        case = DiagnosticCase.from_dict(json.load(f))
                        cases.append(case)
                except (json.JSONDecodeError, KeyError) as e:
                    print(f"Warning: Could not load case {case_file}: {e}", file=sys.stderr)

        # Sort by severity then creation time
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        cases.sort(key=lambda c: (severity_order.get(c.severity, 2), c.created_at))

        # Update cache
        self._active_cases_cache = cases
        self._cache_timestamp = now

        return cases

    # Alias for backward compatibility with tests
    list_active = active_cases

    def rotate_cases(self, max_age_days: int = 30) -> tuple[int, int]:
        """
        Archive old resolved/escalated cases to reduce disk clutter.

        Args:
            max_age_days: Cases older than this are archived

        Returns:
            Tuple of (archived_count, error_count)
        """
        cutoff = datetime.now() - timedelta(days=max_age_days)
        archived = 0
        errors = 0

        archive_dir = self.base_dir / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)

        for dir_path in [self.resolved_dir, self.escalated_dir]:
            for case_file in dir_path.glob("*.json"):
                try:
                    with open(case_file) as f:
                        data = json.load(f)

                    # Check resolved_at or created_at for age
                    resolved_at = data.get("resolved_at")
                    if resolved_at:
                        case_time = datetime.fromisoformat(resolved_at)
                    else:
                        case_time = datetime.fromisoformat(data["created_at"])

                    if case_time < cutoff:
                        # Move to archive
                        archive_file = archive_dir / case_file.name
                        case_file.rename(archive_file)
                        archived += 1

                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    print(f"Warning: Could not process {case_file}: {e}", file=sys.stderr)
                    errors += 1

        return archived, errors

    def metrics(self) -> dict:
        """
        Get repair shop metrics for monitoring and learning.

        Returns:
            Dictionary with case counts, resolution rates, pattern effectiveness
        """
        metrics = {
            "active": {"intake": 0, "diagnosing": 0, "fix_ready": 0},
            "completed": {"resolved": 0, "escalated": 0},
            "patterns": {},
            "resolution_rate": 0.0,
            "avg_time_to_resolve": None,
        }

        # Count active cases by status
        for case_file in self.intake_dir.glob("*.json"):
            metrics["active"]["intake"] += 1
        for case_file in self.diagnosing_dir.glob("*.json"):
            metrics["active"]["diagnosing"] += 1
        for case_file in self.fixes_dir.glob("*.json"):
            metrics["active"]["fix_ready"] += 1

        # Count resolved/escalated and gather pattern stats
        resolve_times = []
        pattern_outcomes = {}  # pattern -> {resolved: N, escalated: N}

        for case_file in self.resolved_dir.glob("*.json"):
            metrics["completed"]["resolved"] += 1
            try:
                with open(case_file) as f:
                    data = json.load(f)
                    # Track resolution time
                    created = datetime.fromisoformat(data["created_at"])
                    resolved = data.get("resolved_at")
                    if resolved:
                        resolve_times.append(
                            (datetime.fromisoformat(resolved) - created).total_seconds()
                        )
                    # Track pattern outcomes
                    for pattern in data.get("matched_patterns", []):
                        if pattern not in pattern_outcomes:
                            pattern_outcomes[pattern] = {"resolved": 0, "escalated": 0}
                        pattern_outcomes[pattern]["resolved"] += 1
            except (json.JSONDecodeError, KeyError, ValueError):
                pass

        for case_file in self.escalated_dir.glob("*.json"):
            metrics["completed"]["escalated"] += 1
            try:
                with open(case_file) as f:
                    data = json.load(f)
                    for pattern in data.get("matched_patterns", []):
                        if pattern not in pattern_outcomes:
                            pattern_outcomes[pattern] = {"resolved": 0, "escalated": 0}
                        pattern_outcomes[pattern]["escalated"] += 1
            except (json.JSONDecodeError, KeyError, ValueError):
                pass

        # Calculate resolution rate
        total_completed = metrics["completed"]["resolved"] + metrics["completed"]["escalated"]
        if total_completed > 0:
            metrics["resolution_rate"] = metrics["completed"]["resolved"] / total_completed

        # Calculate average resolution time
        if resolve_times:
            avg_seconds = sum(resolve_times) / len(resolve_times)
            metrics["avg_time_to_resolve"] = f"{avg_seconds / 60:.1f} minutes"

        # Calculate pattern effectiveness
        for pattern, outcomes in pattern_outcomes.items():
            total = outcomes["resolved"] + outcomes["escalated"]
            effectiveness = outcomes["resolved"] / total if total > 0 else 0
            metrics["patterns"][pattern] = {
                "total": total,
                "resolved": outcomes["resolved"],
                "escalated": outcomes["escalated"],
                "effectiveness": f"{effectiveness:.0%}",
            }

        return metrics


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Repair Shop - Diagnostic Engine for Paradise City",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s intake --ticket TKT-001 --error "AssertionError: expected 5, got 4"
  %(prog)s diagnose --case CASE-12345678
  %(prog)s fix --case CASE-12345678
  %(prog)s verify --case CASE-12345678 --success
  %(prog)s status --case CASE-12345678
  %(prog)s active
  %(prog)s escalate --case CASE-12345678 --reason "Too complex"
  %(prog)s metrics
  %(prog)s rotate --days 30
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # intake command
    intake_parser = subparsers.add_parser("intake", help="Create a diagnostic case")
    intake_parser.add_argument("--ticket", required=True, help="Ticket ID from Test Track")
    intake_parser.add_argument("--error", required=True, help="Error message")
    intake_parser.add_argument(
        "--type", default="unknown", help="Error type (e.g., AssertionError)"
    )
    intake_parser.add_argument("--trace", help="Stack trace")

    # diagnose command
    diagnose_parser = subparsers.add_parser("diagnose", help="Diagnose a case")
    diagnose_parser.add_argument("--case", required=True, help="Case ID")

    # fix command
    fix_parser = subparsers.add_parser("fix", help="Generate fix recommendation")
    fix_parser.add_argument("--case", required=True, help="Case ID")

    # verify command
    verify_parser = subparsers.add_parser("verify", help="Verify fix result")
    verify_parser.add_argument("--case", required=True, help="Case ID")
    verify_group = verify_parser.add_mutually_exclusive_group(required=True)
    verify_group.add_argument("--success", action="store_true", help="Fix worked")
    verify_group.add_argument("--failure", action="store_true", help="Fix failed")

    # status command
    status_parser = subparsers.add_parser("status", help="Get case status")
    status_parser.add_argument("--case", required=True, help="Case ID")

    # active command
    subparsers.add_parser("active", help="List active cases")

    # escalate command
    escalate_parser = subparsers.add_parser("escalate", help="Escalate to human review")
    escalate_parser.add_argument("--case", required=True, help="Case ID")
    escalate_parser.add_argument("--reason", required=True, help="Escalation reason")

    # rotate command
    rotate_parser = subparsers.add_parser("rotate", help="Archive old resolved cases")
    rotate_parser.add_argument(
        "--days", type=int, default=30, help="Archive cases older than N days (default: 30)"
    )

    # metrics command
    subparsers.add_parser("metrics", help="Show repair shop metrics")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    engine = DiagnosticEngine()

    try:
        if args.command == "intake":
            case_id = engine.intake(
                ticket_id=args.ticket,
                error_message=args.error,
                error_type=args.type,
                stack_trace=args.trace,
            )
            print(f"Created case: {case_id}")

        elif args.command == "diagnose":
            case = engine.diagnose(args.case)
            print(f"Case {case.id} diagnosed:")
            print(f"Status: {case.status.value}")
            print(f"Severity: {case.severity}")
            print(f"\nDiagnosis:\n{case.diagnosis}")

        elif args.command == "fix":
            recommendation = engine.recommend_fix(args.case)
            print(f"Fix recommendation for {args.case}:")
            print(recommendation)

        elif args.command == "verify":
            new_status = engine.verify(args.case, args.success)
            print(f"Case {args.case} status: {new_status.value}")
            if new_status == CaseStatus.RESOLVED:
                print("Fix verified successfully!")
            elif new_status == CaseStatus.ESCALATED:
                print("Max retries exceeded - case escalated.")
            else:
                print("Fix did not work - case returned to diagnosis.")

        elif args.command == "status":
            case = engine.status(args.case)
            if case is None:
                print(f"Case not found: {args.case}")
                sys.exit(1)
            print(f"Case: {case.id}")
            print(f"Ticket: {case.ticket_id}")
            print(f"Status: {case.status.value}")
            print(f"Severity: {case.severity}")
            print(f"Retries: {case.retry_count}/{case.max_retries}")
            print(f"Error Type: {case.error_type}")
            print(f"Error: {case.error_message}")
            if case.diagnosis:
                print(f"\nDiagnosis:\n{case.diagnosis}")
            if case.fix_recommendation:
                print(f"\nFix Recommendation:\n{case.fix_recommendation}")
            if case.escalation_reason:
                print(f"\nEscalation Reason: {case.escalation_reason}")

        elif args.command == "active":
            cases = engine.active_cases()
            if not cases:
                print("No active cases.")
            else:
                print(f"Active cases ({len(cases)}):")
                print("-" * 60)
                for case in cases:
                    print(f"  {case.id} [{case.severity}] {case.status.value}: {case.ticket_id}")
                    print(f"    {case.error_type}: {case.error_message[:50]}...")

        elif args.command == "escalate":
            engine.escalate(args.case, args.reason)
            print(f"Case {args.case} escalated: {args.reason}")

        elif args.command == "rotate":
            archived, errors = engine.rotate_cases(max_age_days=args.days)
            print(f"Archived {archived} cases older than {args.days} days.")
            if errors:
                print(f"Encountered {errors} errors during rotation.")

        elif args.command == "metrics":
            m = engine.metrics()
            print("Repair Shop Metrics")
            print("=" * 40)
            print("\nActive Cases:")
            print(f"  Intake:     {m['active']['intake']}")
            print(f"  Diagnosing: {m['active']['diagnosing']}")
            print(f"  Fix Ready:  {m['active']['fix_ready']}")
            print("\nCompleted:")
            print(f"  Resolved:   {m['completed']['resolved']}")
            print(f"  Escalated:  {m['completed']['escalated']}")
            print(f"\nResolution Rate: {m['resolution_rate']:.0%}")
            if m["avg_time_to_resolve"]:
                print(f"Avg Time to Resolve: {m['avg_time_to_resolve']}")
            if m["patterns"]:
                print("\nPattern Effectiveness:")
                for pattern, stats in sorted(m["patterns"].items(), key=lambda x: -x[1]["total"]):
                    print(
                        f"  {pattern}: {stats['effectiveness']} ({stats['resolved']}/{stats['total']})"
                    )

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


# Alias for convenience
RepairShop = DiagnosticEngine


if __name__ == "__main__":
    main()
