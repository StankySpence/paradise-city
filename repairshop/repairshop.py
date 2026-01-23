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
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional
import uuid
import sys as _sys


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
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            escalation_reason=data.get("escalation_reason"),
            matched_patterns=data.get("matched_patterns", []),
            applied_modes=data.get("applied_modes", []),
            severity=data.get("severity", "medium"),
        )


class DiagnosticEngine:
    """
    The Repair Shop's diagnostic engine.

    Manages the lifecycle of diagnostic cases from intake through resolution.
    Uses diagnostic modes to analyze errors and generate fix recommendations.
    """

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
        self.intake_dir = self.base_dir / "intake"
        self.diagnosing_dir = self.base_dir / "diagnosing"
        self.fixes_dir = self.base_dir / "fixes"
        self.resolved_dir = self.base_dir / "resolved"
        self.escalated_dir = self.base_dir / "escalated"

        # Ensure directories exist
        for dir_path in [self.intake_dir, self.diagnosing_dir, self.fixes_dir,
                         self.resolved_dir, self.escalated_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        # Load diagnostic modes
        self.modes = {}
        self.error_patterns = []
        self.severity_mapping = {}
        self._load_diagnostic_modes()

    def _load_diagnostic_modes(self) -> None:
        """Load diagnostic modes from config file."""
        # Try project location first, then package location
        config_paths = [
            Path(__file__).parent / "diagnostic_modes.json",
            self.base_dir / "diagnostic_modes.json",
        ]

        for config_path in config_paths:
            if config_path.exists():
                with open(config_path) as f:
                    config = json.load(f)
                    self.modes = config.get("modes", {})
                    self.error_patterns = config.get("error_patterns", [])
                    self.severity_mapping = config.get("severity_mapping", {})
                return

        # Default modes if no config found
        self.modes = {
            "41": {"name": "Root Cause Analysis", "prompt": "Identify the root cause..."},
            "39": {"name": "Failure Mode Analysis", "prompt": "Analyze how this could fail..."},
            "40": {"name": "Debugging Strategy", "prompt": "Plan debugging approach..."},
            "79": {"name": "Critical Analysis", "prompt": "Critically examine..."},
        }

    def _generate_case_id(self) -> str:
        """Generate a unique case ID."""
        return f"CASE-{uuid.uuid4().hex[:8].upper()}"

    def _find_case_file(self, case_id: str) -> Optional[Path]:
        """Find the file for a given case ID across all directories."""
        for dir_path in [self.intake_dir, self.diagnosing_dir, self.fixes_dir,
                         self.resolved_dir, self.escalated_dir]:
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

    def _save_case(self, case: DiagnosticCase) -> None:
        """Save a case to the appropriate directory based on status."""
        # Determine target directory
        status_to_dir = {
            CaseStatus.INTAKE: self.intake_dir,
            CaseStatus.DIAGNOSING: self.diagnosing_dir,
            CaseStatus.FIX_READY: self.fixes_dir,
            CaseStatus.VERIFYING: self.fixes_dir,
            CaseStatus.RESOLVED: self.resolved_dir,
            CaseStatus.ESCALATED: self.escalated_dir,
        }

        target_dir = status_to_dir[case.status]
        target_file = target_dir / f"{case.id}.json"

        # Remove from old location if it exists elsewhere
        old_file = self._find_case_file(case.id)
        if old_file and old_file != target_file:
            old_file.unlink()

        # Save to new location
        with open(target_file, "w") as f:
            json.dump(case.to_dict(), f, indent=2)

    def _match_error_patterns(self, error_message: str, error_type: str) -> tuple[list[str], list[str], str]:
        """
        Match error against known patterns.

        Returns:
            Tuple of (matched_patterns, recommended_modes, severity)
        """
        matched_patterns = []
        recommended_modes = set()
        categories = set()

        # Check error type and message against patterns
        combined = f"{error_type} {error_message}"

        for pattern_def in self.error_patterns:
            pattern = pattern_def["pattern"]
            if pattern.lower() in combined.lower():
                matched_patterns.append(pattern)
                recommended_modes.update(pattern_def.get("modes", []))
                categories.add(pattern_def.get("category", "unknown"))

        # Determine highest severity from matched categories
        severity_order = ["critical", "high", "medium", "low"]
        max_severity = "medium"
        for category in categories:
            cat_severity = self.severity_mapping.get(category, "medium")
            if severity_order.index(cat_severity) < severity_order.index(max_severity):
                max_severity = cat_severity

        return matched_patterns, list(recommended_modes), max_severity

    def intake(self, ticket_id: str, error_message: str,
               error_type: str = "unknown", stack_trace: str = None) -> str:
        """
        Create a diagnostic case.

        Args:
            ticket_id: The ticket ID from Test Track or other source
            error_message: The error message
            error_type: Type of error (e.g., AssertionError, TypeError)
            stack_trace: Optional stack trace

        Returns:
            The generated case ID
        """
        case_id = self._generate_case_id()

        # Match error patterns to determine modes and severity
        matched_patterns, applied_modes, severity = self._match_error_patterns(
            error_message, error_type
        )

        case = DiagnosticCase(
            id=case_id,
            ticket_id=ticket_id,
            error_type=error_type,
            error_message=error_message,
            stack_trace=stack_trace,
            status=CaseStatus.INTAKE,
            matched_patterns=matched_patterns,
            applied_modes=applied_modes,
            severity=severity,
        )

        self._save_case(case)
        return case_id

    def diagnose(self, case_id: str) -> DiagnosticCase:
        """
        Analyze the error and generate diagnosis.

        Uses reasoning modes: #41 (Root Cause), #39 (Failure Mode), #40 (Debugging)

        Args:
            case_id: The case to diagnose

        Returns:
            The updated diagnostic case

        Raises:
            ValueError: If case not found or not in valid state
        """
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        if case.status not in [CaseStatus.INTAKE, CaseStatus.DIAGNOSING]:
            raise ValueError(f"Case {case_id} is not available for diagnosis (status: {case.status.value})")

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
        self._save_case(case)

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

        case.fix_recommendation = "\n".join(recommendations)
        case.status = CaseStatus.FIX_READY
        self._save_case(case)

        return case.fix_recommendation

    def verify(self, case_id: str, test_result: bool) -> CaseStatus:
        """
        Verify if fix worked.

        Args:
            case_id: The case to verify
            test_result: True if tests pass, False if they fail

        Returns:
            The new case status

        Raises:
            ValueError: If case not found
        """
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        if test_result:
            case.status = CaseStatus.RESOLVED
            case.resolved_at = datetime.now()
            # Send fix verification back to kitchen
            self._on_fix_verified(case)
        else:
            # Fix didn't work - back to diagnosing
            case.status = CaseStatus.DIAGNOSING
            case.fix_recommendation = None  # Clear old recommendation

        self._save_case(case)
        return case.status

    def _on_fix_verified(self, case: DiagnosticCase) -> Optional[str]:
        """
        Handle fix verification by creating a Postal handoff back to Kitchen.

        Args:
            case: The resolved diagnostic case

        Returns:
            Handoff ID if created, None if postal not available
        """
        try:
            # Import postal service (relative path from repairshop)
            postal_dir = Path(__file__).parent.parent / "postal"
            import sys
            if str(postal_dir) not in sys.path:
                sys.path.insert(0, str(postal_dir))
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
                destination="kitchen",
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
            print(f"Warning: Failed to create handoff to kitchen: {e}", file=_sys.stderr)
            return None

    def escalate(self, case_id: str, reason: str) -> None:
        """
        Escalate case to human review.

        Args:
            case_id: The case to escalate
            reason: Reason for escalation

        Raises:
            ValueError: If case not found
        """
        case = self._load_case(case_id)
        if case is None:
            raise ValueError(f"Case not found: {case_id}")

        case.status = CaseStatus.ESCALATED
        case.escalation_reason = reason
        self._save_case(case)

    def status(self, case_id: str) -> Optional[DiagnosticCase]:
        """
        Get case status.

        Args:
            case_id: The case to query

        Returns:
            The diagnostic case or None if not found
        """
        return self._load_case(case_id)

    def active_cases(self) -> list[DiagnosticCase]:
        """
        Get all active cases.

        Returns:
            List of cases not yet resolved or escalated
        """
        cases = []

        for dir_path in [self.intake_dir, self.diagnosing_dir, self.fixes_dir]:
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

        return cases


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
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # intake command
    intake_parser = subparsers.add_parser("intake", help="Create a diagnostic case")
    intake_parser.add_argument("--ticket", required=True, help="Ticket ID from Test Track")
    intake_parser.add_argument("--error", required=True, help="Error message")
    intake_parser.add_argument("--type", default="unknown", help="Error type (e.g., AssertionError)")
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

    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
