#!/usr/bin/env python3
"""
Street Sweeper - Core Sweeper Class for Paradise City.

The Sweeper orchestrates health checks across the city.
Now with remediation capabilities for detected issues.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable, Optional


class SweepLevel(Enum):
    """Level of sweep to perform."""

    QUICK = "quick"  # Fast checks only
    STANDARD = "standard"  # Quick + budget + orphans
    DEEP = "deep"  # Standard + detailed analysis (future)
    FORENSIC = "forensic"  # Full audit with Opus (future)


class CheckStatus(Enum):
    """Status of a health check."""

    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class CheckResult:
    """Result of a single health check."""

    name: str
    status: CheckStatus
    message: str
    details: Optional[dict] = None
    duration_ms: float = 0.0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "duration_ms": self.duration_ms,
        }


@dataclass
class SweepReport:
    """Complete sweep report."""

    level: SweepLevel
    started_at: datetime
    completed_at: Optional[datetime] = None
    checks: list[CheckResult] = field(default_factory=list)
    overall_health: str = "unknown"

    def to_dict(self) -> dict:
        return {
            "level": self.level.value,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "overall_health": self.overall_health,
            "checks": [c.to_dict() for c in self.checks],
            "summary": {
                "total": len(self.checks),
                "passed": sum(1 for c in self.checks if c.status == CheckStatus.PASSED),
                "warning": sum(1 for c in self.checks if c.status == CheckStatus.WARNING),
                "failed": sum(1 for c in self.checks if c.status == CheckStatus.FAILED),
                "skipped": sum(1 for c in self.checks if c.status == CheckStatus.SKIPPED),
            },
        }


class Sweeper:
    """
    Street Sweeper - Health monitoring for Paradise City.

    Runs health checks across all buildings and systems.
    """

    DEFAULT_DATA_DIR = Path.home() / ".autonomous" / "paradise-city" / "streetsweeper"

    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize the Street Sweeper.

        Args:
            data_dir: Directory for sweep reports and state
        """
        self.data_dir = Path(data_dir) if data_dir else self.DEFAULT_DATA_DIR
        self.reports_dir = self.data_dir / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)

        # Lazy import checks
        self._checks_loaded = False

    def _load_checks(self) -> None:
        """Lazy load check modules."""
        if self._checks_loaded:
            return

        from .checks import (
            agent_validation,
            budget,
            buildings,
            cartography,
            data_flow,
            deep,
            execution_pipeline,
            import_validation,
            orphans,
            self_health,
            state,
            terminology,
        )

        self._buildings_check = buildings.check_all_buildings
        self._state_check = state.check_state_files
        self._budget_check = budget.check_budget
        self._orphans_check = orphans.check_orphaned_work
        self._self_health_check = self_health.check_self_health  # Gap 7.3
        self._agent_building_check = agent_validation.check_agent_building_assignment  # Gap 3.2
        self._agent_loops_check = agent_validation.check_agent_loops  # Gap 3.3
        self._import_validation_check = import_validation.check_import_validation
        self._terminology_check = terminology.check_terminology
        self._cartography_check = cartography.check_cartography  # Building diagrams
        self._execution_pipeline_check = (
            execution_pipeline.run_check
        )  # Phase 6: Factory → Immigration
        self._data_flow_check = (
            data_flow.run_check
        )  # Phase 6: Completion → Feedback → Trust → Memory
        self._deep_analysis = (
            deep.run_deep_analysis
        )  # Deep analysis: circular imports, dead code, credential leaks, deprecated APIs
        self._checks_loaded = True

    def sweep(self, level: str = "standard") -> SweepReport:
        """
        Run a health sweep.

        Args:
            level: Sweep level ("quick", "standard", "deep", "forensic")

        Returns:
            SweepReport with all check results
        """
        try:
            sweep_level = SweepLevel(level.lower())
        except ValueError:
            sweep_level = SweepLevel.STANDARD

        report = SweepReport(
            level=sweep_level,
            started_at=datetime.now(),
        )

        self._load_checks()

        # Quick checks (always run)
        report.checks.append(self._buildings_check())
        report.checks.append(self._state_check())
        report.checks.append(self._self_health_check())  # Gap 7.3: Self-health always checked

        # Standard checks
        if sweep_level in (SweepLevel.STANDARD, SweepLevel.DEEP, SweepLevel.FORENSIC):
            report.checks.append(self._budget_check())
            report.checks.append(self._orphans_check())
            report.checks.append(self._agent_building_check())  # Gap 3.2
            report.checks.append(self._agent_loops_check())  # Gap 3.3
            report.checks.append(self._import_validation_check())
            report.checks.append(self._cartography_check())  # Building diagrams
            report.checks.append(self._execution_pipeline_check())  # Phase 6: Pipeline connectivity
            report.checks.append(self._data_flow_check())  # Phase 6: Data flow chain

        # Deep/Forensic - detailed analysis
        if sweep_level in (SweepLevel.DEEP, SweepLevel.FORENSIC):
            # Terminology check (kitchen -> factory)
            report.checks.append(self._terminology_check())
            # Deep analysis: circular imports, dead code, credential leaks, deprecated APIs
            deep_results = self._deep_analysis()
            report.checks.append(deep_results["aggregated"])
            # Optionally add individual checks as well for detailed reporting
            for check_name, check_result in deep_results["individual"].items():
                report.checks.append(check_result)

        # Calculate overall health
        report.completed_at = datetime.now()
        report.overall_health = self._calculate_health(report.checks)

        # Save report
        self._save_report(report)

        return report

    def _calculate_health(self, checks: list[CheckResult]) -> str:
        """Calculate overall health from check results."""
        if not checks:
            return "unknown"

        failed = sum(1 for c in checks if c.status == CheckStatus.FAILED)
        warning = sum(1 for c in checks if c.status == CheckStatus.WARNING)

        if failed > 0:
            return "critical"
        elif warning > 0:
            return "degraded"
        else:
            return "healthy"

    def _save_report(self, report: SweepReport) -> Path:
        """Save sweep report to disk."""
        timestamp = report.started_at.strftime("%Y%m%d-%H%M%S")
        report_path = self.reports_dir / f"sweep-{timestamp}.json"

        tmp_path = report_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(report.to_dict(), indent=2))
        tmp_path.rename(report_path)

        return report_path

    def get_latest_report(self) -> Optional[SweepReport]:
        """Get the most recent sweep report."""
        reports = sorted(self.reports_dir.glob("sweep-*.json"), reverse=True)
        if not reports:
            return None

        data = json.loads(reports[0].read_text())
        return SweepReport(
            level=SweepLevel(data["level"]),
            started_at=datetime.fromisoformat(data["started_at"]),
            completed_at=datetime.fromisoformat(data["completed_at"])
            if data.get("completed_at")
            else None,
            checks=[
                CheckResult(
                    name=c["name"],
                    status=CheckStatus(c["status"]),
                    message=c["message"],
                    details=c.get("details"),
                    duration_ms=c.get("duration_ms", 0.0),
                )
                for c in data.get("checks", [])
            ],
            overall_health=data.get("overall_health", "unknown"),
        )

    def status(self) -> dict:
        """Get sweeper status summary."""
        latest = self.get_latest_report()
        reports = list(self.reports_dir.glob("sweep-*.json"))

        return {
            "total_reports": len(reports),
            "latest_sweep": latest.started_at.isoformat() if latest else None,
            "latest_health": latest.overall_health if latest else "unknown",
            "reports_dir": str(self.reports_dir),
        }

    def get_remediation_plan(self, check_names: Optional[list[str]] = None) -> "RemediationReport":
        """
        Get a remediation plan for failed checks.

        Args:
            check_names: Specific checks to get plans for. If None, gets all.

        Returns:
            RemediationReport with plans for all fixable issues
        """
        from .checks import budget, buildings, cartography, orphans, state
        from .remediation import RemediationReport

        report = RemediationReport(
            started_at=datetime.now(),
            dry_run=True,
        )

        # Map of check modules with remediation support
        remediation_modules = {
            "buildings": buildings,
            "state_files": state,
            "budget": budget,
            "orphans": orphans,
            "cartography": cartography,
        }

        for name, module in remediation_modules.items():
            if check_names and name not in check_names:
                continue

            if hasattr(module, "get_remediation_plan") and hasattr(module, "CAN_REMEDIATE"):
                if module.CAN_REMEDIATE:
                    plan = module.get_remediation_plan()
                    if plan.actions:
                        # Convert plan to a result for the report
                        from .remediation import RemediationResult, RemediationStatus

                        report.results.append(
                            RemediationResult(
                                check_name=name,
                                status=RemediationStatus.SKIPPED,
                                message=f"Plan: {len(plan.actions)} action(s) available",
                                details={"plan": plan.to_dict()},
                            )
                        )

        report.completed_at = datetime.now()
        return report

    def remediate(
        self,
        check_names: Optional[list[str]] = None,
        dry_run: bool = False,
        confirm_callback: Optional[Callable[[str], bool]] = None,
    ) -> "RemediationReport":
        """
        Attempt to fix detected issues.

        Args:
            check_names: Specific checks to remediate. If None, remediates all.
            dry_run: If True, only report what would be done without making changes.
            confirm_callback: Optional callback for confirmation prompts.
                              Takes a description string, returns True to proceed.

        Returns:
            RemediationReport with results of all remediation attempts
        """
        from .checks import budget, buildings, cartography, orphans, state
        from .remediation import RemediationReport, RemediationResult, RemediationStatus

        report = RemediationReport(
            started_at=datetime.now(),
            dry_run=dry_run,
        )

        # Map of check modules with remediation support
        remediation_modules = {
            "buildings": buildings,
            "state_files": state,
            "budget": budget,
            "orphans": orphans,
            "cartography": cartography,
        }

        for name, module in remediation_modules.items():
            if check_names and name not in check_names:
                continue

            if not (hasattr(module, "remediate") and hasattr(module, "CAN_REMEDIATE")):
                continue

            if not module.CAN_REMEDIATE:
                continue

            # Get the plan first to check if confirmation is needed
            if hasattr(module, "get_remediation_plan"):
                plan = module.get_remediation_plan()

                if not plan.actions:
                    continue  # Nothing to fix

                # Check for destructive actions and confirm if needed
                if plan.requires_confirmation and plan.has_destructive_actions:
                    if confirm_callback:
                        description = plan.describe()
                        if not confirm_callback(description):
                            report.results.append(
                                RemediationResult(
                                    check_name=name,
                                    status=RemediationStatus.SKIPPED,
                                    message="Skipped: User declined confirmation",
                                    details={"plan": plan.to_dict()},
                                )
                            )
                            continue
                    elif not dry_run:
                        # No callback provided and destructive - skip in non-dry-run
                        report.results.append(
                            RemediationResult(
                                check_name=name,
                                status=RemediationStatus.SKIPPED,
                                message="Skipped: Destructive actions require confirmation",
                                details={"plan": plan.to_dict()},
                            )
                        )
                        continue

            # Execute remediation
            try:
                result = module.remediate(dry_run=dry_run)
                report.results.append(result)
            except Exception as e:
                report.results.append(
                    RemediationResult(
                        check_name=name,
                        status=RemediationStatus.FAILED,
                        message=f"Remediation error: {type(e).__name__}: {str(e)[:50]}",
                    )
                )

        report.completed_at = datetime.now()

        # Save remediation report
        if not dry_run:
            self._save_remediation_report(report)

        return report

    def _save_remediation_report(self, report: "RemediationReport") -> Path:
        """Save remediation report to disk."""
        timestamp = report.started_at.strftime("%Y%m%d-%H%M%S")
        report_path = self.reports_dir / f"remediation-{timestamp}.json"

        tmp_path = report_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(report.to_dict(), indent=2))
        tmp_path.rename(report_path)

        return report_path

    def fix(
        self,
        check_names: Optional[list[str]] = None,
        force: bool = False,
    ) -> "RemediationReport":
        """
        Convenience method: remediate issues with automatic confirmation.

        Args:
            check_names: Specific checks to fix. If None, fixes all.
            force: If True, proceed with destructive actions without asking.

        Returns:
            RemediationReport with results
        """
        if force:
            return self.remediate(
                check_names=check_names,
                dry_run=False,
                confirm_callback=lambda _: True,
            )
        else:
            return self.remediate(
                check_names=check_names,
                dry_run=False,
            )
